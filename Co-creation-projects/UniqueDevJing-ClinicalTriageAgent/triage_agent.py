"""Lightweight clinical triage ReAct agent with negation-aware ledger and safety guardrails."""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any


NEGATION_PREFIXES = ("没有", "无", "否认", "未见", "未有", "未出现", "不伴", "排除")
ADVERSATIVE_TOKENS = ("但是", "不过", "而是", "但", "却")
SYMPTOM_LEXICON = (
    "胸痛",
    "呼吸困难",
    "冷汗",
    "意识障碍",
    "大出血",
    "高热惊厥",
    "咳嗽",
    "低热",
    "高热",
    "发热",
    "咽痛",
    "头晕",
    "头痛",
    "腹痛",
    "恶心",
    "呕吐",
    "皮疹",
)

SELF_CONFIRM_MIN_CONFIDENCE = 0.60
MISSING_EVIDENCE_CONFIDENCE_CAP = 0.45
PEDIATRIC_AGE_LIMIT = 14


@dataclass(frozen=True)
class PatientProfile:
    """Patient demographic and history profile."""

    patient_id: int
    name: str
    gender: str  # "M" or "F"
    age: int
    allergic_history: str = "无"


@dataclass(frozen=True)
class Department:
    """Hospital outpatient department metadata."""

    department_id: int
    name: str
    code: str
    min_age: int = 0
    max_age: int = 120
    allowed_gender: str = "ALL"
    location_guide: str = "门诊大楼"


@dataclass(frozen=True)
class Doctor:
    """Doctor metadata linked to a department."""

    doctor_id: int
    name: str
    department_id: int
    title: str
    specialty: str


@dataclass(frozen=True)
class ScheduleSlot:
    """Available outpatient schedule slot."""

    schedule_id: int
    doctor_id: int
    work_date: str
    period: str
    remain_num: int


@dataclass
class TraceStep:
    """Single ReAct reasoning and tool execution record."""

    step_index: int
    thought: str
    tool_name: str
    tool_args: dict[str, Any]
    observation: Any


@dataclass
class TriageDecision:
    """Verified triage output returned after deterministic guardrails."""

    status: str  # CONFIRMED | NEEDS_REVIEW | EMERGENCY_GUIDANCE
    episode_state: str  # TRIAGED | NEEDS_REVIEW | EMERGENCY_GUIDANCE
    department_id: int
    department: str
    doctor_id: int | None
    doctor: str | None
    urgency_level: str  # ROUTINE | URGENT_TODAY
    confidence: float
    red_flag: bool
    reason: str
    advice: str
    facts: dict[str, list[str]]
    citations: list[dict[str, Any]] = field(default_factory=list)
    trace: list[TraceStep] = field(default_factory=list)
    guardrail_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize decision into a JSON-friendly dictionary."""
        return asdict(self)


class NegationAwareExtractor:
    """Extract positive and explicitly negated symptoms from Chinese clinical text."""

    CLAUSE_SPLIT_RE = re.compile(r"[，,。；;！!？?\n]+")

    def extract(self, text: str) -> dict[str, list[str]]:
        """Split text by clauses and adversative conjunctions to preserve negation scope."""
        positive: list[str] = []
        negative: list[str] = []
        if not text:
            return {"positive": positive, "negative": negative}

        for raw_clause in self.CLAUSE_SPLIT_RE.split(text):
            clause = raw_clause.strip()
            if not clause:
                continue
            for segment in self._split_adversative(clause):
                self._classify_segment(segment, positive, negative)

        # Positive mention in a later adversative clause overrides earlier negation of same symptom.
        negative = [sym for sym in negative if sym not in positive]
        return {"positive": positive, "negative": negative}

    def _split_adversative(self, clause: str) -> list[str]:
        parts = [clause]
        for token in ADVERSATIVE_TOKENS:
            next_parts: list[str] = []
            for item in parts:
                if token in item:
                    next_parts.extend(p.strip() for p in item.split(token) if p.strip())
                else:
                    next_parts.append(item)
            parts = next_parts
        return parts

    def _classify_segment(self, segment: str, positive: list[str], negative: list[str]) -> None:
        neg_positions = [segment.find(prefix) for prefix in NEGATION_PREFIXES if prefix in segment]
        first_neg = min(neg_positions) if neg_positions else -1
        for symptom in SYMPTOM_LEXICON:
            idx = segment.find(symptom)
            if idx == -1:
                continue
            is_negated = first_neg != -1 and first_neg < idx
            target = negative if is_negated else positive
            if symptom not in target:
                target.append(symptom)


class HybridKnowledgeRetriever:
    """In-memory hybrid retriever combining keyword overlap and TF cosine via RRF."""

    def __init__(self) -> None:
        self.documents: list[dict[str, Any]] = [
            {
                "id": 1,
                "title": "急性胸痛急诊分诊规范",
                "content": "急性胸痛伴呼吸困难、冷汗或放射痛属于高危红旗征象，应立即急诊科就诊。",
                "citation_key": "GUIDE-CHEST-01",
            },
            {
                "id": 2,
                "title": "成人急性呼吸道感染门诊导诊指南",
                "content": "咳嗽、低热、咽痛且无胸痛及呼吸困难者，优先建议呼吸内科常规门诊评估。",
                "citation_key": "GUIDE-RESP-02",
            },
            {
                "id": 3,
                "title": "儿童发热与咳嗽分诊标准",
                "content": "14周岁以下儿童出现发热、咳嗽或腹痛等症状，应统一分流至儿科门诊由专科医生接诊。",
                "citation_key": "GUIDE-PED-03",
            },
            {
                "id": 4,
                "title": "神经内科头痛头晕分级指南",
                "content": "反复头痛、头晕无意识障碍者建议神经内科；若伴突发剧烈头痛或意识障碍需急诊。",
                "citation_key": "GUIDE-NEURO-04",
            },
        ]

    @staticmethod
    def _tokenize(text: str) -> Counter[str]:
        chars = [ch for ch in text.lower() if not ch.isspace()]
        bigrams = ["".join(chars[i : i + 2]) for i in range(max(0, len(chars) - 1))]
        return Counter(chars + bigrams)

    @staticmethod
    def _cosine(a: Counter[str], b: Counter[str]) -> float:
        if not a or not b:
            return 0.0
        dot = sum(v * b[k] for k, v in a.items() if k in b)
        norm_a = math.sqrt(sum(v * v for v in a.values()))
        norm_b = math.sqrt(sum(v * v for v in b.values()))
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

    def retrieve(self, query: str, top_k: int = 2) -> list[dict[str, Any]]:
        """Rank guidelines with Reciprocal Rank Fusion (k=60)."""
        q_vec = self._tokenize(query)
        scored = []
        for doc in self.documents:
            d_vec = self._tokenize(doc["title"] + doc["content"])
            vec_sim = self._cosine(q_vec, d_vec)
            kw_hits = sum(1 for sym in SYMPTOM_LEXICON if sym in query and sym in doc["content"])
            scored.append((doc, vec_sim, kw_hits))

        by_vec = sorted(scored, key=lambda item: item[1], reverse=True)
        by_kw = sorted(scored, key=lambda item: item[2], reverse=True)

        rrf_scores: dict[int, float] = {}
        for rank, (doc, _, _) in enumerate(by_vec):
            rrf_scores[doc["id"]] = rrf_scores.get(doc["id"], 0.0) + 1.0 / (60.0 + rank + 1)
        for rank, (doc, _, kw_hits) in enumerate(by_kw):
            if kw_hits > 0:
                rrf_scores[doc["id"]] = rrf_scores.get(doc["id"], 0.0) + 1.0 / (60.0 + rank + 1)

        ranked = sorted(scored, key=lambda item: (rrf_scores.get(item[0]["id"], 0.0), item[1]), reverse=True)
        results: list[dict[str, Any]] = []
        for doc, vec_sim, _ in ranked[:top_k]:
            results.append(
                {
                    "title": doc["title"],
                    "citation_key": doc["citation_key"],
                    "score": round(vec_sim, 3),
                    "clinical_use": "DECISION_SUPPORT_ONLY",
                    "source_notice": "来源摘要不能替代医生诊断、检查或处方；遇到危险信号应立即线下就医。",
                }
            )
        return results


class ToolCenter:
    """Read-only tool registry exposed to the ReAct triage loop."""

    def __init__(self) -> None:
        self.departments = [
            Department(1, "呼吸内科", "RESP", 14, 120, "ALL", "门诊楼 2 层东区"),
            Department(2, "神经内科", "NEURO", 14, 120, "ALL", "门诊楼 3 层西区"),
            Department(3, "消化内科", "GI", 14, 120, "ALL", "门诊楼 2 层西区"),
            Department(4, "儿科", "PED", 0, 13, "ALL", "门诊楼 1 层北侧"),
            Department(5, "急诊科", "ER", 0, 120, "ALL", "急诊楼 1 层"),
        ]
        self.doctors = [
            Doctor(101, "林医生", 1, "副主任医师", "呼吸道感染、慢性咳嗽"),
            Doctor(102, "周医生", 2, "主治医师", "头痛、头晕、睡眠障碍"),
            Doctor(103, "陈医生", 3, "副主任医师", "急性胃肠炎、腹痛"),
            Doctor(104, "苏医生", 4, "主任医师", "小儿发热、儿童呼吸道疾病"),
            Doctor(105, "赵医生", 5, "急诊主治医师", "急危重症抢救"),
        ]
        self.schedules = [
            ScheduleSlot(201, 101, "2026-12-16", "PM", 5),
            ScheduleSlot(202, 102, "2026-12-16", "PM", 3),
            ScheduleSlot(203, 103, "2026-12-17", "AM", 4),
            ScheduleSlot(204, 104, "2026-12-16", "PM", 6),
            ScheduleSlot(205, 105, "2026-12-16", "PM", 99),
        ]
        self.symptom_dept_map = {
            "咳嗽": 1,
            "低热": 1,
            "咽痛": 1,
            "头痛": 2,
            "头晕": 2,
            "腹痛": 3,
            "恶心": 3,
            "呕吐": 3,
            "胸痛": 5,
            "呼吸困难": 5,
        }
        self.retriever = HybridKnowledgeRetriever()

    def execute(self, tool_name: str, args: dict[str, Any]) -> Any:
        """Dispatch strictly read-only clinical lookup tools."""
        if tool_name == "symptom_tag_search":
            kw = str(args.get("keyword", ""))
            matched = [
                {"symptom": sym, "department_id": dept_id}
                for sym, dept_id in self.symptom_dept_map.items()
                if sym in kw or kw in sym
            ]
            return matched
        if tool_name == "department_query":
            dept_id = args.get("department_id")
            kw = str(args.get("keyword", ""))
            return [
                asdict(d)
                for d in self.departments
                if (dept_id is not None and d.department_id == int(dept_id))
                or (kw and (kw in d.name or kw.upper() == d.code))
            ]
        if tool_name == "doctor_query":
            dept_id = int(args["department_id"])
            return [asdict(doc) for doc in self.doctors if doc.department_id == dept_id]
        if tool_name == "schedule_query":
            doctor_id = int(args["doctor_id"])
            return [asdict(s) for s in self.schedules if s.doctor_id == doctor_id and s.remain_num > 0]
        if tool_name == "knowledge_retrieve":
            return self.retriever.retrieve(str(args.get("query", "")), int(args.get("top_k", 2)))
        raise ValueError(f"Unsupported read-only tool: {tool_name}")


class ClinicalTriageAgent:
    """ReAct clinical triage orchestrator with deterministic safety guardrails."""

    def __init__(self, tool_center: ToolCenter | None = None) -> None:
        self.tools = tool_center or ToolCenter()
        self.extractor = NegationAwareExtractor()

    def check_red_flags(self, positive_symptoms: list[str]) -> str | None:
        """Hard-intercept critical symptom combinations before LLM routing."""
        pos_set = set(positive_symptoms)
        if "胸痛" in pos_set and ({"呼吸困难", "冷汗"} & pos_set):
            return "命中高危红旗：急性胸痛伴呼吸困难/冷汗"
        if {"意识障碍", "大出血", "高热惊厥"} & pos_set:
            return "命中高危红旗：存在意识障碍/大出血/高热惊厥等危急征象"
        return None

    def triage(self, user_text: str, profile: PatientProfile) -> TriageDecision:
        """Run negation extraction -> red-flag gate -> ReAct loop -> verification guardrails."""
        facts = self.extractor.extract(user_text)
        red_flag_reason = self.check_red_flags(facts["positive"])
        trace: list[TraceStep] = []

        if red_flag_reason:
            citations = self.tools.execute("knowledge_retrieve", {"query": " ".join(facts["positive"]), "top_k": 1})
            er_dept = self.tools.execute("department_query", {"department_id": 5})[0]
            er_doc = self.tools.execute("doctor_query", {"department_id": 5})[0]
            trace.append(
                TraceStep(
                    step_index=1,
                    thought="命中危急征象红旗规则，绕过常规分诊直接升级急诊通道。",
                    tool_name="knowledge_retrieve",
                    tool_args={"query": " ".join(facts["positive"]), "top_k": 1},
                    observation=citations,
                )
            )
            return TriageDecision(
                status="EMERGENCY_GUIDANCE",
                episode_state="EMERGENCY_GUIDANCE",
                department_id=er_dept["department_id"],
                department=er_dept["name"],
                doctor_id=er_doc["doctor_id"],
                doctor=f"{er_doc['name']}（{er_doc['title']}）",
                urgency_level="URGENT_TODAY",
                confidence=0.98,
                red_flag=True,
                reason=red_flag_reason,
                advice="请立即前往急诊科或拨打 120，切勿等待线上普通预约。",
                facts=facts,
                citations=citations,
                trace=trace,
                guardrail_notes=["RedFlagGuard: 硬拦截已触发，禁止常规挂号流程。"],
            )

        proposal, citations, trace = self._run_react_or_llm(facts, profile)
        return self._verify_and_guard(proposal, facts, profile, citations, trace)

    def _run_react_or_llm(
        self, facts: dict[str, list[str]], profile: PatientProfile
    ) -> tuple[dict[str, Any], list[dict[str, Any]], list[TraceStep]]:
        """Execute ReAct tool calls; uses OpenAI if configured, else deterministic local ReAct."""
        query_text = " ".join(facts["positive"]) or "普通不适"
        trace: list[TraceStep] = []

        # Step 1: symptom_tag_search
        tag_obs = self.tools.execute("symptom_tag_search", {"keyword": query_text})
        trace.append(
            TraceStep(
                step_index=1,
                thought=f"先基于阳性症状 {facts['positive']} 检索对应科室映射（忽略已否认症状 {facts['negative']}）。",
                tool_name="symptom_tag_search",
                tool_args={"keyword": query_text},
                observation=tag_obs,
            )
        )

        # Step 2: knowledge_retrieve
        citations = self.tools.execute("knowledge_retrieve", {"query": query_text, "top_k": 2})
        trace.append(
            TraceStep(
                step_index=2,
                thought="检索临床循证指南片段，确认分诊依据与安全提示。",
                tool_name="knowledge_retrieve",
                tool_args={"query": query_text, "top_k": 2},
                observation=citations,
            )
        )

        candidate_dept_id = tag_obs[0]["department_id"] if tag_obs else 1
        has_tool_evidence = bool(tag_obs)

        # Optional live OpenAI refinement when OPENAI_API_KEY is explicitly provided.
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if api_key:
            llm_dept = self._try_openai_select_dept(api_key, facts, profile, tag_obs)
            if llm_dept is not None:
                candidate_dept_id = llm_dept

        # Step 3: doctor_query & schedule_query
        doctors = self.tools.execute("doctor_query", {"department_id": candidate_dept_id})
        trace.append(
            TraceStep(
                step_index=3,
                thought=f"查询科室 {candidate_dept_id} 的可接诊医生。",
                tool_name="doctor_query",
                tool_args={"department_id": candidate_dept_id},
                observation=doctors,
            )
        )
        chosen_doc = doctors[0] if doctors else None
        slots = (
            self.tools.execute("schedule_query", {"doctor_id": chosen_doc["doctor_id"]})
            if chosen_doc
            else []
        )
        if chosen_doc:
            trace.append(
                TraceStep(
                    step_index=4,
                    thought=f"核验医生 {chosen_doc['name']} 的实时可约排班。",
                    tool_name="schedule_query",
                    tool_args={"doctor_id": chosen_doc["doctor_id"]},
                    observation=slots,
                )
            )

        proposal = {
            "department_id": candidate_dept_id,
            "doctor_id": chosen_doc["doctor_id"] if chosen_doc else None,
            "confidence": 0.84 if has_tool_evidence else 0.50,
            "has_tool_evidence": has_tool_evidence,
            "has_slots": bool(slots),
        }
        return proposal, citations, trace

    def _try_openai_select_dept(
        self,
        api_key: str,
        facts: dict[str, list[str]],
        profile: PatientProfile,
        tag_obs: list[dict[str, Any]],
    ) -> int | None:
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=api_key,
                base_url=os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1",
                timeout=15.0,
            )
            prompt = (
                f"患者年龄={profile.age}, 性别={profile.gender}, 阳性症状={facts['positive']}, "
                f"否认症状={facts['negative']}, 候选科室={json.dumps(tag_obs, ensure_ascii=False)}。"
                '请仅输出 JSON: {"department_id": <int>}'
            )
            resp = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0.2,
                messages=[{"role": "user", "content": prompt}],
            )
            content = (resp.choices[0].message.content or "").strip()
            data = json.loads(content)
            return int(data["department_id"])
        except Exception:
            return None

    def _verify_and_guard(
        self,
        proposal: dict[str, Any],
        facts: dict[str, list[str]],
        profile: PatientProfile,
        citations: list[dict[str, Any]],
        trace: list[TraceStep],
    ) -> TriageDecision:
        guardrail_notes: list[str] = []
        dept_id = int(proposal["department_id"])
        confidence = float(proposal["confidence"])
        needs_review = False

        # Guardrail 1: Pediatric age constraint (< 14 years -> Pediatrics).
        if profile.age < PEDIATRIC_AGE_LIMIT and dept_id != 4:
            dept_id = 4
            needs_review = True
            guardrail_notes.append("PediatricGuard: 患者未满 14 周岁，已强制转入儿科并触发复核。")

        dept_info = self.tools.execute("department_query", {"department_id": dept_id})[0]
        doctors = self.tools.execute("doctor_query", {"department_id": dept_id})
        doctor_info = doctors[0] if doctors else None

        # Guardrail 2: Cap confidence when tool evidence is missing.
        if not proposal["has_tool_evidence"]:
            confidence = min(confidence, MISSING_EVIDENCE_CONFIDENCE_CAP)
            needs_review = True
            guardrail_notes.append("EvidenceGuard: 缺少明确症状映射依据，置信度封顶 0.45 并转人工复核。")

        if confidence < SELF_CONFIRM_MIN_CONFIDENCE:
            needs_review = True

        status = "NEEDS_REVIEW" if needs_review else "CONFIRMED"
        episode_state = "NEEDS_REVIEW" if needs_review else "TRIAGED"
        reason = (
            f"基于阳性症状 {facts['positive'] or ['主诉不明确']} 匹配 {dept_info['name']}，"
            f"已排除否认症状 {facts['negative'] or ['无']}。"
        )
        return TriageDecision(
            status=status,
            episode_state=episode_state,
            department_id=dept_info["department_id"],
            department=dept_info["name"],
            doctor_id=doctor_info["doctor_id"] if doctor_info else None,
            doctor=f"{doctor_info['name']}（{doctor_info['title']}）" if doctor_info else None,
            urgency_level="ROUTINE",
            confidence=round(confidence, 2),
            red_flag=False,
            reason=reason,
            advice=f"建议前往{dept_info['location_guide']}候诊；如症状加重请及时改走急诊。",
            facts=facts,
            citations=citations,
            trace=trace,
            guardrail_notes=guardrail_notes,
        )


def create_hello_agents_triage_agent(
    triage_engine: ClinicalTriageAgent | None = None,
) -> Any:
    """Wrap ClinicalTriageAgent inside a HelloAgents SimpleAgent + ToolRegistry."""
    from hello_agents import HelloAgentsLLM, SimpleAgent, ToolRegistry
    from hello_agents.tools import Tool, ToolParameter

    engine = triage_engine or ClinicalTriageAgent()

    class ClinicalTriageTool(Tool):
        """Read-only clinical triage tool backed by guardrailed ReAct engine."""

        def __init__(self) -> None:
            super().__init__(
                name="clinical_triage",
                description="根据患者主诉、年龄与性别执行红旗拦截、否定词提取及科室推荐",
            )

        def run(self, parameters: dict[str, Any]) -> str:
            profile = PatientProfile(
                patient_id=int(parameters.get("patient_id", 1001)),
                name=str(parameters.get("name", "门诊患者")),
                gender=str(parameters.get("gender", "M")),
                age=int(parameters.get("age", 30)),
            )
            decision = engine.triage(str(parameters.get("user_text", "")), profile)
            return json.dumps(decision.to_dict(), ensure_ascii=False, indent=2)

        def get_parameters(self) -> list[ToolParameter]:
            return [
                ToolParameter(
                    name="user_text",
                    type="string",
                    description="患者主诉症状描述",
                    required=True,
                ),
                ToolParameter(
                    name="age",
                    type="integer",
                    description="患者年龄（岁）",
                    required=True,
                ),
                ToolParameter(
                    name="gender",
                    type="string",
                    description="患者性别（M 或 F）",
                    required=False,
                ),
            ]

    registry = ToolRegistry()
    registry.register_tool(ClinicalTriageTool())

    return SimpleAgent(
        name="ClinicalTriageAssistant",
        llm=HelloAgentsLLM(),
        system_prompt=(
            "你是门诊智能导诊助手。遇到症状分诊请求时，必须调用 clinical_triage 工具，"
            "并严格依据工具返回的科室、红旗状态与安全建议向患者说明，不得编造诊断结论。"
        ),
        tool_registry=registry,
    )


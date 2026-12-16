"""Verification tests for ClinicalTriageAgent guardrails and negation-aware extraction."""

from triage_agent import ClinicalTriageAgent, NegationAwareExtractor, PatientProfile


def test_negation_and_adversative_scope() -> None:
    extractor = NegationAwareExtractor()
    facts = extractor.extract("没有胸痛和呼吸困难，但咳嗽、低热三天")
    assert "胸痛" in facts["negative"]
    assert "呼吸困难" in facts["negative"]
    assert "咳嗽" in facts["positive"]
    assert "低热" in facts["positive"]


def test_routine_triage_with_negated_red_flag() -> None:
    agent = ClinicalTriageAgent()
    profile = PatientProfile(patient_id=1, name="张先生", gender="M", age=32)
    decision = agent.triage("没有胸痛和呼吸困难，但咳嗽、低热三天，咽痛", profile)
    assert decision.red_flag is False
    assert decision.status == "CONFIRMED"
    assert decision.department == "呼吸内科"
    assert len(decision.trace) >= 3


def test_red_flag_hard_interception() -> None:
    agent = ClinicalTriageAgent()
    profile = PatientProfile(patient_id=2, name="李女士", gender="F", age=58)
    decision = agent.triage("突发剧烈胸痛伴呼吸困难和冷汗", profile)
    assert decision.red_flag is True
    assert decision.status == "EMERGENCY_GUIDANCE"
    assert decision.department == "急诊科"
    assert decision.urgency_level == "URGENT_TODAY"


def test_pediatric_guardrail_routes_under_14_to_pediatrics() -> None:
    agent = ClinicalTriageAgent()
    profile = PatientProfile(patient_id=3, name="小宇", gender="M", age=8)
    decision = agent.triage("咳嗽、低热两天", profile)
    assert decision.department == "儿科"
    assert decision.status == "NEEDS_REVIEW"
    assert any("PediatricGuard" in note for note in decision.guardrail_notes)


if __name__ == "__main__":
    test_negation_and_adversative_scope()
    test_routine_triage_with_negated_red_flag()
    test_red_flag_hard_interception()
    test_pediatric_guardrail_routes_under_14_to_pediatrics()
    print("All 4 verification checks passed.")

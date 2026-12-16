import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.config import AppError, Settings
from src.services import parse_object, TavilySearch
from src.workflow import MAX_ROUNDS, Store, Workflow, first_release_requirements, review_import_preview
from tests.support import BRIEF, ModelDouble, SearchDouble


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "projects.sqlite3"
        self.store = Store(self.path)
        self.model, self.search = ModelDouble(), SearchDouble()
        self.flow = Workflow(self.store, self.model, self.search)
        self.state = self.flow.create("我希望自己管理任务，第一版不做支付。")

    def confirmed(self):
        self.flow.confirm(self.state, copy.deepcopy(BRIEF))
        return self.state

    def generate_requirements(self, *features):
        original = self.model.run

        def write_requirements(role, context):
            result = original(role, context)
            if role == "writer":
                result["requirements"] = [
                    {"name": name, "description": description, "acceptance": "模型建议的验收条件"}
                    for name, description in features
                ]
            return result

        with patch.object(self.model, "run", side_effect=write_requirements):
            self.flow.generate(self.state, False)

    def test_interview_passes_history_and_saves_updated_brief(self):
        self.flow.interview(self.state)
        self.flow.add_answer(self.state, "主要在工作时添加")
        self.flow.interview(self.state)
        self.assertEqual(self.model.calls[-1][1]["conversation"][-1]["content"], "主要在工作时添加")
        self.assertEqual(self.store.get(self.state["id"])["round"], 2)

    def test_answer_cannot_be_added_twice_before_processing(self):
        with self.assertRaises(AppError):
            self.flow.add_answer(self.state, "重复回答")

    def test_round_cap_moves_to_confirmation(self):
        self.state["round"] = MAX_ROUNDS - 1
        self.flow.interview(self.state)
        self.assertTrue(self.state["ready"])
        self.assertEqual(self.state["question"], "")
        with self.assertRaises(AppError):
            self.flow.interview(self.state)

    def test_confirmation_is_required_for_generation(self):
        with self.assertRaises(AppError):
            self.flow.generate(self.state, False)
        self.assertFalse(self.model.calls)

    def test_confirmed_snapshot_is_independent(self):
        self.confirmed()
        self.state["brief"]["exclusions"] = "手动改动草稿"
        self.assertEqual(self.state["confirmed_brief"]["exclusions"], "不做支付")

    def test_generation_keeps_confirmed_requirements_and_cites_sources(self):
        self.confirmed()
        self.flow.generate(self.state, True)
        self.assertEqual([r for r, _ in self.model.calls], ["research", "assess", "writer", "audit"])
        self.assertIn("不做支付", self.state["report"])
        self.assertIn("https://example.com/test-only", self.state["report"])
        self.assertIn("验收条件：", self.state["report"])
        for _, context in self.model.calls:
            self.assertEqual(context["confirmed_brief"], BRIEF)

    def test_unknown_citation_removed(self):
        self.confirmed()
        self.model.invalid_source = True
        self.flow.generate(self.state, True)
        self.assertEqual(self.state["competitors"], [])
        self.assertTrue(any("移除" in n for n in self.state["notices"]))
        self.assertNotIn("S99", self.state["report"])

    def test_failed_search_does_not_invent_competitors(self):
        self.confirmed()
        self.search.fail = True
        self.flow.generate(self.state, True)
        self.assertEqual(self.state["competitors"], [])
        self.assertNotIn("research", [r for r, _ in self.model.calls])
        self.assertIn("搜索失败", self.state["report"])

    def test_skipping_search_is_explicit(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        self.assertFalse(self.search.calls)
        self.assertIn("未进行联网", self.state["report"])

    def test_conflicts_are_reported_without_changing_confirmation(self):
        self.confirmed()
        self.model.conflicts = ["测试冲突：与用户排除支付的要求矛盾"]
        self.flow.generate(self.state, False)
        self.assertIn("需要优先修正的需求冲突", self.state["report"])
        self.assertEqual(self.state["confirmed_brief"], BRIEF)

    def test_missing_audit_conflicts_does_not_replace_report(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        previous = self.store.get(self.state["id"])
        original = self.model.run

        def omit_conflicts(role, context):
            return {} if role == "audit" else original(role, context)

        with patch.object(self.model, "run", side_effect=omit_conflicts), self.assertRaises(AppError) as raised:
            self.flow.generate(self.state, False)
        self.assertEqual(raised.exception.status, 502)
        self.assertIn("冲突列表", str(raised.exception))
        saved = self.store.get(self.state["id"])
        self.assertEqual(saved["stage"], "audit")
        self.assertEqual(saved["report_id"], previous["report_id"])
        self.assertEqual(saved["report"], previous["report"])

    def test_reopening_invalidates_all_derived_results(self):
        self.confirmed()
        self.flow.generate(self.state, True)
        self.flow.reopen(self.state)
        self.assertIsNone(self.state["confirmed_brief"])
        for key in ("report", "sources", "competitors", "conflicts"):
            self.assertFalse(self.state[key])
        self.assertIsNone(self.state["prd"])

    def test_report_replacement_archives_read_only_deliverables_in_order(self):
        self.assertNotIn("report_history", self.state)
        self.confirmed()
        self.flow.generate(self.state, False)
        self.assertNotIn("report_history", self.store.get(self.state["id"]))
        first_id = self.state["report_id"]
        self.flow.review_requirement(self.state, 0, "first_release", "保存后刷新还能看到任务", first_id)
        self.flow.generate_acceptance(self.state)
        suite = self.state["acceptance_suite"]
        self.flow.mark_acceptance(self.state, suite["id"], "F01", "passed")
        first = copy.deepcopy(self.state)

        self.flow.generate(self.state, False)
        second_id = self.state["report_id"]
        self.assertNotEqual(first_id, second_id)
        snapshot, = self.state["report_history"]
        self.assertEqual(snapshot, {"id": first_id, "title": first["title"],
                                    "generated_at": first["report_generated_at"], "archived_at": snapshot["archived_at"],
                                    "report_id": first_id, "report": first["report"],
                                    "first_release": first_release_requirements(first),
                                    "acceptance_suite": first["acceptance_suite"]})
        self.assertGreaterEqual(snapshot["archived_at"], snapshot["generated_at"])
        suite["cases"][0]["steps"].append("不应出现在历史版本里的步骤")
        self.assertEqual(snapshot["acceptance_suite"], first["acceptance_suite"])
        with self.assertRaises(AppError):
            self.flow.review_requirement(self.state, 0, "later", "旧版不能再评审", first_id)
        with self.assertRaises(AppError):
            self.flow.mark_acceptance(self.state, suite["id"], "F01", "needs_fix")

        self.flow.generate(self.state, False)
        restored = Store(self.path).get(self.state["id"])
        self.assertEqual([version["id"] for version in restored["report_history"]], [second_id, first_id])
        self.assertEqual(restored["report_history"][1], snapshot)

    def test_reopening_legacy_report_archives_once_without_inventing_generation_time(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        report = self.state["report"]
        title = self.state["title"]
        for key in ("report_id", "report_generated_at", "prd_reviews"):
            self.state.pop(key)
        self.store.save(self.state)

        self.flow.reopen(self.state)
        restored = Store(self.path).get(self.state["id"])
        self.assertFalse(restored["report"])
        snapshot, = restored["report_history"]
        self.assertTrue(snapshot["id"])
        self.assertEqual(snapshot["title"], title)
        self.assertIsNone(snapshot["report_id"])
        self.assertIsNone(snapshot["generated_at"])
        self.assertEqual(snapshot["report"], report)
        self.assertEqual(snapshot["first_release"], [])
        self.assertIsNone(snapshot["acceptance_suite"])

        self.flow.reopen(restored)
        self.flow.confirm(restored, {**BRIEF, "title": "新名字"})
        self.flow.generate(restored, False)
        self.assertEqual(restored["report_history"], [snapshot])

    def test_review_import_preview_requires_both_reports_and_allows_empty_candidates(self):
        with self.assertRaises(AppError) as no_reports:
            review_import_preview(self.state)
        self.assertEqual(no_reports.exception.status, 409)

        self.confirmed()
        self.flow.generate(self.state, False)
        with self.assertRaises(AppError) as no_history:
            review_import_preview(self.state)
        self.assertEqual(no_history.exception.status, 409)

        self.flow.generate(self.state, False)
        self.assertEqual(review_import_preview(self.state)["candidates"], [])

    def test_review_import_preview_matches_unique_exact_pairs_from_latest_archive(self):
        self.confirmed()
        self.generate_requirements(("更早的功能", "说明未变"))
        self.flow.review_requirement(self.state, 0, "first_release", "更早的验收条件", self.state["report_id"])
        self.generate_requirements(
            ("名称与说明都一致", "说明未变"), ("名称不变", "旧说明"),
            ("旧版重复", "同一说明"), ("旧版重复", "同一说明"),
            ("新版重复", "同一说明"), ("待确认功能", "说明未变"), ("以后做的功能", "说明未变"),
        )
        source = self.state["report_id"]
        for index in range(6):
            self.flow.review_requirement(self.state, index, "first_release", f"旧验收条件 {index}", source)
        self.flow.review_requirement(self.state, 6, "later", "延期验收条件", source)

        self.generate_requirements(
            ("更早的功能", "说明未变"), ("新版重复", "同一说明"),
            ("名称与说明都一致", "说明未变"), ("名称不变", "新说明"),
            ("旧版重复", "同一说明"), ("新版重复", "同一说明"),
            ("待确认功能", "说明未变"), ("以后做的功能", "说明未变"),
        )
        current = self.state["report_id"]
        self.flow.review_requirement(self.state, 1, "pending", "仍需验证", current)
        self.flow.review_requirement(self.state, 6, "pending", "人工写过的待确认条件", current)

        self.assertEqual(review_import_preview(self.state), {
            "report_id": current, "source_version_id": source, "acceptance_suite_id": None,
            "candidates": [{"index": 2, "id": "F03", "name": "名称与说明都一致", "description": "说明未变",
                            "previous_acceptance": "旧验收条件 0", "current_acceptance": "模型建议的验收条件"}],
        })

    def test_import_selected_reviews_preserves_archive_and_clears_current_suite_in_one_save(self):
        self.confirmed()
        self.generate_requirements(("功能一", "说明一"), ("功能二", "说明二"))
        self.state.pop("report_id")
        self.state.pop("report_generated_at")
        self.flow.review_requirement(self.state, 0, "first_release", "旧条件一", None)
        self.flow.review_requirement(self.state, 1, "first_release", "旧条件二", None)
        self.flow.generate_acceptance(self.state)
        old_suite = self.state["acceptance_suite"]
        self.flow.mark_acceptance(self.state, old_suite["id"], "F01", "passed")

        self.generate_requirements(("功能二", "说明二"), ("功能一", "说明一"), ("新增功能", "说明三"))
        self.state.pop("report_id")
        self.state.pop("report_generated_at")
        self.flow.review_requirement(self.state, 2, "first_release", "当前人工条件", None)
        self.flow.generate_acceptance(self.state)
        current_suite = self.state["acceptance_suite"]
        previous_history = copy.deepcopy(self.state["report_history"])
        preview = review_import_preview(self.state)
        self.assertEqual([item["index"] for item in preview["candidates"]], [0, 1])
        self.assertIsNone(preview["report_id"])
        self.assertEqual(preview["source_version_id"], previous_history[0]["id"])
        self.assertEqual(preview["acceptance_suite_id"], current_suite["id"])

        with patch.object(self.store, "save", wraps=self.store.save) as save:
            self.flow.import_reviews(self.state, [1], None, preview["source_version_id"], current_suite["id"])
        save.assert_called_once()
        saved = self.store.get(self.state["id"])
        self.assertEqual(saved["prd_reviews"], {"1": {"decision": "first_release", "acceptance": "旧条件一"},
                                                "2": {"decision": "first_release", "acceptance": "当前人工条件"}})
        self.assertIsNone(saved["acceptance_suite"])
        self.assertEqual(saved["report_history"], previous_history)
        self.assertEqual(saved["report_history"][0]["acceptance_suite"], old_suite)
        self.assertIn("生成时间：未记录", saved["report"])
        self.assertIn("验收条件（用户评审）：旧条件一", saved["report"])
        self.assertNotIn("旧条件二", saved["report"])

    def test_import_reviews_rejects_invalid_or_stale_requests_without_partial_changes(self):
        self.confirmed()
        features = (("功能一", "说明一"), ("功能二", "说明二"), ("功能三", "说明三"))
        self.generate_requirements(*features)
        old = self.state["report_id"]
        self.flow.review_requirement(self.state, 0, "first_release", "旧条件一", old)
        self.flow.review_requirement(self.state, 1, "first_release", "旧条件二", old)
        self.generate_requirements(*features)
        preview = review_import_preview(self.state)
        current = preview["report_id"]
        source = preview["source_version_id"]
        prior = self.store.get(self.state["id"])

        for indices in (None, "0", [], [True], [-1], [0.0], [[0]], [0, 0]):
            with self.subTest(indices=indices), self.assertRaises(AppError) as invalid:
                self.flow.import_reviews(self.state, indices, current, source, None)
            self.assertEqual(invalid.exception.status, 400)
        for args in (([0], old, source, None), ([0], current, "old-version", None), ([0, 99], current, source, None)):
            with self.subTest(args=args), self.assertRaises(AppError) as stale:
                self.flow.import_reviews(self.state, *args)
            self.assertEqual(stale.exception.status, 409)
        self.assertEqual(self.store.get(self.state["id"]), prior)

        self.flow.review_requirement(self.state, 2, "first_release", "新增条件", current)
        self.flow.generate_acceptance(self.state)
        after_suite = self.store.get(self.state["id"])
        with self.assertRaises(AppError) as stale:
            self.flow.import_reviews(self.state, [0], current, source, None)
        self.assertEqual(stale.exception.status, 409)
        self.assertEqual(self.store.get(self.state["id"]), after_suite)

        self.flow.review_requirement(self.state, 0, "pending", "人工待确认", current)
        after_review = self.store.get(self.state["id"])
        with self.assertRaises(AppError) as stale:
            self.flow.import_reviews(self.state, [1, 0], current, source, after_suite["acceptance_suite"]["id"])
        self.assertEqual(stale.exception.status, 409)
        self.assertEqual(self.store.get(self.state["id"]), after_review)

    def test_regeneration_failures_keep_saved_report_until_retry_succeeds(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        self.model.conflicts = ["上一版的待解决冲突"]
        self.flow.generate(self.state, True)
        old_id = self.state["report_id"]
        self.flow.review_requirement(self.state, 0, "first_release", "上一版的用户验收条件", old_id)
        result_fields = ("report", "report_id", "report_generated_at", "prd", "prd_reviews", "assessment",
                         "sources", "competitors", "research_summary", "conflicts", "notices", "report_history")
        previous = self.store.get(self.state["id"])
        self.model.conflicts = []

        for stage, role in (("research", "research"), ("assess", "assess"), ("writing", "writer"), ("audit", "audit")):
            with self.subTest(stage=stage):
                self.model.fail = role
                with self.assertRaises(AppError):
                    self.flow.generate(self.state, True)
                saved = self.store.get(self.state["id"])
                self.assertEqual(saved["stage"], stage)
                for key in result_fields:
                    self.assertEqual(saved[key], previous[key], key)
                    self.assertEqual(self.state[key], previous[key], key)

        self.model.fail = None
        with patch.object(self.search, "search", return_value=[]):
            self.flow.generate(self.state, True)
        current = self.store.get(self.state["id"])
        self.assertEqual(current["stage"], "done")
        self.assertNotEqual(current["report_id"], old_id)
        self.assertNotEqual(current["report_generated_at"], previous["report_generated_at"])
        self.assertEqual(current["prd_reviews"], {})
        self.assertEqual(current["conflicts"], [])
        self.assertEqual(current["sources"], [])
        self.assertIn("未获得竞品资料", current["report"])
        self.assertNotIn("上一版的用户验收条件", current["report"])
        self.assertEqual(current["report_history"][0]["report_id"], old_id)
        self.assertEqual(current["report_history"][1:], previous["report_history"])

    def test_interrupted_regeneration_keeps_report_readable_during_run_and_restart(self):
        self.confirmed()
        self.flow.generate(self.state, True)
        old_report = self.state["report"]
        old_prd = copy.deepcopy(self.state["prd"])
        self.state["busy"] = True
        original = self.model.run

        def interrupt_at_audit(role, context):
            if role == "audit":
                running = self.store.get(self.state["id"])
                self.assertTrue(running["busy"])
                self.assertEqual(running["stage"], "audit")
                self.assertFalse(running["online"])
                self.assertEqual(running["report"], old_report)
                self.assertEqual(running["prd"], old_prd)
                self.assertTrue(running["sources"])
                self.assertNotIn("report_history", running)
                raise KeyboardInterrupt()
            return original(role, context)

        with patch.object(self.model, "run", side_effect=interrupt_at_audit), self.assertRaises(KeyboardInterrupt):
            self.flow.generate(self.state, False)

        restored = Store(self.path).get(self.state["id"])
        self.assertFalse(restored["busy"])
        self.assertIn("中断", restored["error"])
        self.assertEqual(restored["report"], old_report)
        self.assertEqual(restored["prd"], old_prd)
        self.assertTrue(restored["sources"])
        self.assertNotIn("report_history", restored)

    def test_initial_generation_failure_does_not_publish_partial_results(self):
        self.confirmed()
        self.model.fail = "audit"
        with self.assertRaises(AppError):
            self.flow.generate(self.state, True)
        saved = self.store.get(self.state["id"])
        self.assertEqual(saved["stage"], "audit")
        self.assertFalse(saved["report"])
        for key in ("report_id", "prd", "assessment"):
            self.assertIsNone(saved[key])
        self.assertEqual(saved["sources"], [])
        self.assertEqual(saved["competitors"], [])

    def test_acceptance_uses_reviewed_requirements_in_prd_order_for_legacy_report(self):
        self.confirmed()
        original = self.model.run

        def model_reply(role, context):
            result = original(role, context)
            if role == "writer":
                item = result["requirements"][0]
                result["requirements"].extend([{**item, "name": "检索任务"}, {**item, "name": "查看任务"}])
            if role == "acceptance":
                result["cases"].reverse()
                result["cases"][0]["status"] = "passed"
            return result

        with patch.object(self.model, "run", side_effect=model_reply):
            self.flow.generate(self.state, False)
            self.state.pop("report_id")
            self.state.pop("report_generated_at")
            self.state.pop("acceptance_suite")
            self.flow.review_requirement(self.state, 2, "first_release", "列表显示同名任务", None)
            self.flow.review_requirement(self.state, 0, "first_release", "保存后返回列表", None)
            report = self.state["report"]
            self.assertIn("生成时间：未记录", report)
            self.flow.generate_acceptance(self.state)

        requirements = first_release_requirements(self.state)
        self.assertEqual(self.model.calls[-1], ("acceptance", {"requirements": requirements}))
        self.assertEqual([item["id"] for item in requirements], ["F01", "F03"])
        self.assertEqual(self.state["report"], report)
        self.assertEqual(self.state["stage"], "done")
        suite = self.state["acceptance_suite"]
        self.assertIsNone(suite["report_id"])
        self.assertEqual([(case["requirement_id"], case["acceptance"], case["status"]) for case in suite["cases"]],
                         [("F01", "保存后返回列表", "pending"), ("F03", "列表显示同名任务", "pending")])
        self.flow.mark_acceptance(self.state, suite["id"], "F03", "needs_fix")
        self.flow.review_requirement(self.state, 1, "later", "以后增加检索", None)
        self.flow.review_requirement(self.state, 0, "first_release", " 保存后返回列表 ", None)
        self.assertEqual(self.store.get(self.state["id"])["acceptance_suite"]["cases"][1]["status"], "needs_fix")
        self.flow.review_requirement(self.state, 0, "first_release", "保存后可继续编辑", None)
        self.assertIsNone(self.state["acceptance_suite"])
        with self.assertRaises(AppError) as stale:
            self.flow.mark_acceptance(self.state, suite["id"], "F03", "passed")
        self.assertEqual(stale.exception.status, 409)

    def test_acceptance_rejects_missing_wrong_duplicate_and_empty_case_fields(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        with self.assertRaises(AppError) as no_selection:
            self.flow.generate_acceptance(self.state)
        self.assertEqual(no_selection.exception.status, 409)
        self.flow.review_requirement(self.state, 0, "first_release", "任务可见", self.state["report_id"])
        report = self.state["report"]
        case = {"requirement_id": "F01", "steps": ["打开任务列表"], "expected": "任务可见"}
        for cases in ([], [{**case, "requirement_id": "F02"}], [case, case],
                      [{**case, "steps": []}], [{**case, "steps": ["打开列表", " "]}], [{**case, "expected": " "}]):
            with self.subTest(cases=cases), patch.object(self.model, "run", return_value={"cases": cases}):
                with self.assertRaises(AppError) as invalid:
                    self.flow.generate_acceptance(self.state)
                self.assertEqual(invalid.exception.status, 502)
                saved = self.store.get(self.state["id"])
                self.assertEqual(saved["report"], report)
                self.assertIsNone(saved["acceptance_suite"])
        self.flow.generate_acceptance(self.state)
        self.assertTrue(self.state["acceptance_suite"]["cases"])

    def test_acceptance_survives_failed_prd_generation_and_clears_on_new_report(self):
        self.confirmed()
        self.flow.generate(self.state, False)
        self.flow.review_requirement(self.state, 0, "first_release", "任务可见", self.state["report_id"])
        self.flow.generate_acceptance(self.state)
        suite = copy.deepcopy(self.state["acceptance_suite"])
        self.model.fail = "writer"
        with self.assertRaises(AppError):
            self.flow.generate(self.state, False)
        self.assertEqual(self.store.get(self.state["id"])["acceptance_suite"], suite)

        self.model.fail = None
        self.flow.generate(self.state, False)
        self.assertNotEqual(self.state["report_id"], suite["report_id"])
        self.assertIsNone(self.state["acceptance_suite"])
        self.flow.review_requirement(self.state, 0, "first_release", "任务重新可见", self.state["report_id"])
        self.flow.generate_acceptance(self.state)
        self.flow.reopen(self.state)
        self.assertIsNone(self.store.get(self.state["id"])["acceptance_suite"])

    def test_model_failure_keeps_answer_for_retry(self):
        original = copy.deepcopy(self.state["messages"])
        self.model.fail = "interview"
        with self.assertRaises(AppError):
            self.flow.interview(self.state)
        self.assertEqual(self.state["messages"], original)
        self.model.fail = None
        self.flow.interview(self.state)
        self.assertEqual(sum(m["role"] == "user" for m in self.state["messages"]), 1)

    def test_restart_recovers_busy_projects(self):
        self.state["busy"] = True
        self.store.save(self.state)
        restored = Store(self.path).get(self.state["id"])
        self.assertFalse(restored["busy"])
        self.assertIn("中断", restored["error"])

    def test_missing_required_confirmation_fields_rejected(self):
        with self.assertRaises(AppError):
            self.flow.confirm(self.state, {"title": "只有名字"})

    def test_empty_prd_rejected(self):
        self.confirmed()
        original = self.model.run
        self.model.run = lambda role, ctx: {"requirements": []} if role == "writer" else original(role, ctx)
        with self.assertRaises(AppError):
            self.flow.generate(self.state, False)
        self.assertEqual(self.state["report"], "")


class BoundaryTests(unittest.TestCase):
    def test_json_fence_is_supported_but_bad_payload_rejected(self):
        self.assertEqual(parse_object('```json\n{"ready":true}\n```'), {"ready": True})
        for payload in ("[]", "null", "报告：{}", '{"broken"'):
            with self.subTest(payload=payload), self.assertRaises(AppError):
                parse_object(payload)

    def test_settings_do_not_reveal_secrets(self):
        cfg = Settings(model="test", api_key="test-secret-value", search_key="test-search-secret")
        self.assertNotIn("test-secret-value", str(cfg.public()))
        self.assertNotIn("test-search-secret", repr(cfg))

    def test_invalid_service_address_rejected(self):
        for address in ("file:///tmp/key", "https://user:password@example.com/v1", "missing-host"):
            with self.subTest(address=address), self.assertRaises(AppError):
                Settings(model="test", api_key="test-key", base_url=address).validate()

    def test_search_key_required(self):
        with self.assertRaises(AppError):
            TavilySearch("").search("query")

    def test_search_filters_unsafe_urls_and_duplicates(self):
        import io, json
        payload = {"results": [{"url": "javascript:alert(1)", "title": "bad"},
                    {"url": "https://example.com", "title": "test", "content": "text"},
                    {"url": "https://example.com", "title": "duplicate"}]}
        with patch("src.services.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())):
            result = TavilySearch("test-key").search("query")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "S1")


if __name__ == "__main__":
    unittest.main()

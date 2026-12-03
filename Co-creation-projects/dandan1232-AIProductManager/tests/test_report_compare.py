import unittest
from textwrap import dedent

from src.report_compare import compare_reports


class ReportCompareTests(unittest.TestCase):
    def test_compares_saved_chinese_prd_by_section_and_heading(self):
        previous = dedent("""\
            # 任务助手 · 产品需求文档

            生成时间：2026-11-27T10:00:00+00:00

            ## 1. 已确认需求

            ### 目标用户
            管理个人任务的开发者

            ### 使用场景
            工作时记录任务

            ## 4. 功能设计建议

            以下为待评审建议，需由用户确认后再进入开发。

            ### F01 添加任务
            输入任务名称后保存
            验收条件：任务显示在列表

            ### F02 删除任务
            点击删除后任务消失
            """)
        current = (previous.replace("2026-11-27T10:00:00", "2026-11-28T10:00:00")
                   .replace("工作时记录任务", "交接时记录任务")
                   .replace("验收条件：任务显示在列表", "验收条件：保存后刷新仍能看到任务")
                   .replace("### F02 删除任务\n点击删除后任务消失", "### F03 搜索任务\n按任务名称检索"))
        self.assertEqual(compare_reports(previous, current), [
            {"section": "1. 已确认需求", "heading": "使用场景", "changes": [
                {"type": "modified", "before": ["工作时记录任务"], "after": ["交接时记录任务"]},
            ]},
            {"section": "4. 功能设计建议", "heading": "F01 添加任务", "changes": [
                {"type": "modified", "before": ["验收条件：任务显示在列表"],
                 "after": ["验收条件：保存后刷新仍能看到任务"]},
            ]},
            {"section": "4. 功能设计建议", "heading": "F03 搜索任务", "changes": [
                {"type": "added", "before": [], "after": ["按任务名称检索"]},
            ]},
            {"section": "4. 功能设计建议", "heading": "F02 删除任务", "changes": [
                {"type": "removed", "before": ["点击删除后任务消失"], "after": []},
            ]},
        ])

    def test_pairs_changed_lines_and_keeps_separate_insertions_and_deletions(self):
        previous = "## 7. 待确认问题\n- 旧问题\n- 保留一\n- 可删除\n- 保留二\n"
        current = "## 7. 待确认问题\n- 新问题\n- 保留一\n- 保留二\n- 新增问题\n"
        self.assertEqual(compare_reports(previous, current), [
            {"section": "7. 待确认问题", "heading": None, "changes": [
                {"type": "modified", "before": ["- 旧问题"], "after": ["- 新问题"]},
                {"type": "removed", "before": ["- 可删除"], "after": []},
                {"type": "added", "before": [], "after": ["- 新增问题"]},
            ]},
        ])

    def test_ignores_only_metadata_time_and_empty_lines(self):
        title = "# 任务助手\n支持交接 · 产品需求文档\n"
        previous = title + "\n生成时间：2026-11-28\n\n## 资料来源\n生成时间：每天 12 点\n"
        current = (title + "生成时间：未记录\n \n## 资料来源\n\n生成时间：每天 12 点  \n").replace("\n", "\r\n")
        self.assertEqual(compare_reports(previous, current), [])
        self.assertEqual(compare_reports(previous, current.replace("12 点", "13 点")), [
            {"section": "资料来源", "heading": None, "changes": [
                {"type": "modified", "before": ["生成时间：每天 12 点"], "after": ["生成时间：每天 13 点"]},
            ]},
        ])

    def test_repeated_sections_and_headings_are_kept_separate(self):
        previous = ("## 功能\n### 设置\nA\n### 设置\nB\n"
                    "## 功能\n### 设置\nC\n## 测试\n### 设置\nD\n")
        current = previous.replace("A", "A1").replace("B", "B1").replace("C", "C1").replace("D", "D1")
        result = compare_reports(previous, current)
        self.assertEqual([(block["section"], block["heading"]) for block in result],
                         [("功能", "设置"), ("功能", "设置"), ("功能", "设置"), ("测试", "设置")])
        self.assertEqual([block["changes"] for block in result], [
            [{"type": "modified", "before": [line], "after": [line + "1"]}] for line in "ABCD"
        ])

    def test_preserves_heading_changes_even_when_a_section_is_empty(self):
        previous = "## 已确认需求\n### 旧标题\n\n## 移除章节\n"
        current = "## 已确认需求\n### 新标题\n\n## 新增章节\n"
        result = compare_reports(previous, current)
        self.assertEqual([(block["section"], block["heading"], block["changes"][0]["type"]) for block in result], [
            ("已确认需求", "新标题", "added"), ("已确认需求", "旧标题", "removed"),
            ("新增章节", None, "added"), ("移除章节", None, "removed"),
        ])

    def test_treats_headings_inside_a_code_fence_as_body_text(self):
        previous = ("# 操作示例\n```text\n### 输入示例甲\n生成时间：2026-11-27\n```\n"
                    "生成时间：2026-11-28\n")
        current = previous.replace("示例甲", "示例乙").replace("11-27", "11-26").replace("11-28", "11-29")
        self.assertEqual(compare_reports(previous, current), [
            {"section": "文档开头", "heading": None, "changes": [
                {"type": "modified", "before": ["### 输入示例甲", "生成时间：2026-11-27"],
                 "after": ["### 输入示例乙", "生成时间：2026-11-26"]},
            ]},
        ])

    def test_large_repeated_block_is_reported_as_one_change(self):
        previous = "## 记录\n" + "重复记录\n" * 600
        current = previous + "新增记录\n"
        self.assertEqual(compare_reports(previous, current), [
            {"section": "记录", "heading": None, "changes": [
                {"type": "modified", "before": ["重复记录"] * 600, "after": ["重复记录"] * 600 + ["新增记录"]},
            ]},
        ])

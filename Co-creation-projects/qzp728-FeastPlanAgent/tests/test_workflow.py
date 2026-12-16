import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.models import BanquetRequest
from src.tools import MenuBudgetService, PublishedMenuExampleService, RegionalEtiquetteService, SeatingPlanService, VenueSearchService


ROOT = Path(__file__).resolve().parents[1]


class FeastPlanToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads((ROOT / "data/cases/shenzhen_wedding.json").read_text(encoding="utf-8"))

    def test_table_count_and_assignment(self) -> None:
        request = BanquetRequest.from_dict(self.data)
        result = SeatingPlanService().execute(self.data)
        self.assertEqual(request.table_count, 2)
        self.assertEqual(sum(len(table["guests"]) for table in result.data), 21)
        self.assertEqual(result.data[0]["name"], "主桌")
        self.assertEqual(result.data[0]["guests"][0]["name"], "新郎父亲")
        self.assertEqual(result.data[0]["guests"][1]["name"], "新娘父亲")
        self.assertTrue({"新郎", "新娘"}.issubset({guest["name"] for guest in result.data[0]["guests"]}))

    def test_budget_balances(self) -> None:
        result = MenuBudgetService().execute(self.data)
        self.assertEqual(sum(result.data["预算"].values()), 30000)
        self.assertEqual(result.data["主菜建议"], [])
        self.assertIn("不会套用", result.data["结构说明"])

    def test_verified_local_menu_can_be_used(self) -> None:
        research = {
            "menu": {
                "structure": ["1 道头盘", "8 道热菜", "1 道汤品"],
                "main_dishes": ["清蒸鱼", "豉油鸡"],
                "notes": ["菜单以当地酒店公开套餐为参考。"],
                "source_urls": ["https://example.com/shenzhen-wedding-menu"],
            }
        }
        result = MenuBudgetService().execute({**self.data, "research": research})
        self.assertIn("清蒸鱼", result.data["主菜建议"])
        self.assertIn("头盘", result.data["每桌菜品结构"][0])

    def test_source_without_dish_details_does_not_create_menu(self) -> None:
        research = {
            "menu": {
                "structure": [],
                "main_dishes": [],
                "notes": ["来源只说明采用当地菜式，未列出菜单。"],
                "source_urls": ["https://example.com/venue-page"],
            }
        }
        result = MenuBudgetService().execute({**self.data, "research": research})
        self.assertEqual(result.data["主菜建议"], [])
        self.assertIn("不会套用", result.data["结构说明"])

    def test_regional_profile_matches_preference(self) -> None:
        result = RegionalEtiquetteService().execute(self.data)
        self.assertEqual(result.data["profile"], "未取得经审校的本地菜单证据")
        self.assertIn("不套用", result.data["menu_focus"])

    def test_shenzhen_wedding_catalog_prioritizes_table_fit(self) -> None:
        result = VenueSearchService().execute(self.data)
        self.assertEqual(result.data[0]["name"], "天瑞轩粤菜餐厅")
        self.assertEqual(result.data[0]["price_from"], "¥3,588/桌起")
        self.assertTrue(result.data[0]["source_url"].startswith("https://"))

    def test_published_menu_examples_keep_source_and_are_not_empty(self) -> None:
        result = PublishedMenuExampleService().execute(self.data)
        self.assertEqual(len(result.data), 2)
        self.assertIn("金猪", "、".join(result.data[0]["dishes"]))
        self.assertTrue(result.data[1]["source_url"].startswith("https://"))


    def test_cli_shenzhen_sample_without_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            shutil.copy2(ROOT / "main.py", checkout / "main.py")
            shutil.copytree(ROOT / "src", checkout / "src", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(ROOT / "data", checkout / "data")

            subprocess.run(
                [sys.executable, "-B", "main.py", "--input", "data/cases/shenzhen_wedding.json",
                 "--output", "result/banquet_plan.md"],
                cwd=checkout,
                env={"HOME": tmp},
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )

            report = (checkout / "result/banquet_plan.md").read_text(encoding="utf-8")
            self.assertIn("- 宾客人数：21 人", report)
            self.assertIn("- 桌数：2 桌", report)
            self.assertIn("- 总预算：¥30,000", report)
            self.assertIn("尚未取得经审校的当地婚宴菜单证据", report)


if __name__ == "__main__":
    unittest.main()

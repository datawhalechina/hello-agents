"""在 backend 目录用 python -m unittest discover -s tests -p 'trip_planning_test.py' 运行。"""

import json
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agents.trip_planner_agent import MultiAgentTripPlanner
from app.api.routes import trip


class TripPlanningTest(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(trip.router, prefix="/api")
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        # 只替换外部服务，保留实际规划流程、数据校验和 HTTP 响应。
        self.planner = MultiAgentTripPlanner.__new__(MultiAgentTripPlanner)
        for name in ("attraction_agent", "weather_agent", "hotel_agent", "planner_agent"):
            agent = Mock()
            agent.run.return_value = "查询成功"
            setattr(self.planner, name, agent)

        self.request = {
            "city": "上海", "start_date": "2027-02-17", "end_date": "2027-02-17",
            "travel_days": 1, "transportation": "公共交通", "accommodation": "经济型酒店",
        }
        self.plan = {
            "city": "上海", "start_date": "2027-02-17", "end_date": "2027-02-17",
            "overall_suggestions": "建议提前预约",
            "days": [{
                "date": "2027-02-17", "day_index": 0, "description": "外滩散步",
                "transportation": "公共交通", "accommodation": "经济型酒店",
            }],
        }

    def submit(self):
        with patch.object(trip, "get_trip_planner_agent", return_value=self.planner):
            return self.client.post("/api/trip/plan", json=self.request)

    def test_upstream_failure_does_not_return_a_placeholder_trip(self):
        self.planner.attraction_agent.run.side_effect = TimeoutError("internal timeout details")
        response = self.submit()
        self.assertEqual(response.status_code, 502)
        self.assertTrue(response.json()["detail"])
        self.assertNotIn("internal timeout details", response.text)
        self.assertNotIn("data", response.json())
        self.planner.planner_agent.run.assert_not_called()

    def test_invalid_planner_output_is_not_a_success(self):
        empty_plan = json.dumps({**self.plan, "days": []})
        for reply in ("抱歉，无法生成计划", '{"city":', "{}", '```json\n{"days": []}\n```', empty_plan):
            with self.subTest(reply=reply):
                self.planner.planner_agent.run.return_value = reply
                response = self.submit()
                self.assertEqual(response.status_code, 502)
                self.assertTrue(response.json()["detail"])
                self.assertNotIn("data", response.json())

    def test_missing_day_is_not_a_complete_trip(self):
        self.request.update(travel_days=2, end_date="2027-02-18")
        self.plan["end_date"] = "2027-02-18"
        self.planner.planner_agent.run.return_value = json.dumps(self.plan)
        self.assertEqual(self.submit().status_code, 502)

    def test_success_preserves_planned_itinerary(self):
        raw = json.dumps(self.plan, ensure_ascii=False)
        for reply in (raw, f"```json\n{raw}\n```"):
            with self.subTest(reply=reply):
                self.planner.planner_agent.run.return_value = reply
                response = self.submit()
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertTrue(payload["success"])
                self.assertEqual(payload["data"]["days"][0]["description"], "外滩散步")

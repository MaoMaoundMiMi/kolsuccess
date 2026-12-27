import json
from pathlib import Path
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

import agent_bridge as bridge

from agent_bridge import (
    ToolError, call_tool, check_negotiation_items, filter_creators, plan_invite_batch,
    render_report, run_workflow,
)


HERE = Path(__file__).resolve().parent


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.project = {"projectId": "p", "expired": False, "historyStatus": "empty"}
        self.data = json.loads((HERE / "fixtures" / "fixtures.json").read_text(encoding="utf-8"))

    def test_simultaneous_field_errors(self):
        row = self.data["creators"][4]
        row.update(resolvedEmail="bad", collectedAt="2026-12-25T08:00:00+08:65")
        _, log = self.report()
        for key in ("region", "follower", "resolvedEmail", "collectedAt"):
            self.assertIn("field=" + key, log)

    def test_limit_includes_valid_addresses_with_prior_send(self):
        rows = [{"creatorId": str(i), "resolvedEmail": f"{i}@example.invalid"} for i in range(201)]
        with self.assertRaises(bridge.Limit):
            plan_invite_batch(rows, self.project | {"queuedOrSentCreatorIds": ["0"]})

    def test_filter_defaults_strict_contact_and_order(self):
        creators = [{"creatorId": key, "platform": platform, "hasContact": contact}
                    for key, platform, contact in [("b", "TikTok", True), ("a", "TikTok", True),
                                                    ("c", "TikTok", 1), ("d", "Instagram", True)]]
        self.assertEqual([c["creatorId"] for c in filter_creators(creators, {})], ["a", "b"])

    def test_keyword_and_inclusive_bounds(self):
        creator = {"creatorId": "a", "name": "Élodie", "platform": "TikTok",
                   "region": "FR", "language": "fr", "skinTone": "medium",
                   "gender": "female", "hasContact": True, "follower": 100,
                   "avgViews": 40}
        criteria = {"region": "FR", "language": "fr", "skinTone": "medium",
                    "gender": "female", "mode": "keyword", "aiQuery": "ÉLO",
                    "followerMin": 100, "followerMax": 100, "avgViewsMin": 40}
        self.assertEqual(filter_creators([creator], criteria), [creator])
        with self.assertRaises(bridge.Invalid):
            filter_creators([creator], criteria | {"avgViewsMax": 39})
        self.assertEqual(filter_creators([creator], {"avgViewsMax": 39}), [])

    def test_plan_deduplicates_and_hides_email(self):
        rows = plan_invite_batch([
            {"creatorId": "a", "resolvedEmail": "USER@example.invalid"},
            {"creatorId": "a"}, {"creatorId": "b", "resolvedEmail": " user@example.invalid "},
            {"creatorId": "c", "email": "custom@example.invalid"},
        ], self.project)
        self.assertEqual([row["reason"] for row in rows],
                         ["eligible", "duplicate_in_request", "duplicate_email", "no_email"])
        self.assertNotIn("@", str(rows))

    def test_input_and_unique_limits(self):
        rows = [{"creatorId": str(i), "resolvedEmail": f"u{i}@example.invalid"} for i in range(201)]
        self.assertEqual(len(plan_invite_batch(rows[:200] + [rows[0]], self.project)), 201)
        with self.assertRaisesRegex(ValueError, "batch_limit_exceeded"):
            plan_invite_batch(rows, self.project)
        with self.assertRaisesRegex(ValueError, "input_limit_exceeded"):
            plan_invite_batch([rows[0]] * 1001, self.project)

    def test_expired_and_existing_invite(self):
        rows = [{"creatorId": "a", "resolvedEmail": "u@example.invalid"}]
        self.assertEqual(plan_invite_batch(rows, self.project | {"expired": True})[0]["reason"],
                         "project_expired")
        result = plan_invite_batch(rows, self.project | {"queuedOrSentCreatorIds": ["a"]})
        self.assertEqual(result[0]["reason"], "already_queued_or_sent")

    def test_negotiation_alignment(self):
        self.assertTrue(check_negotiation_items([{}], [{}]))
        self.assertFalse(check_negotiation_items([{}], [{}, {}]))

    def report(self, data=None, tool=None):
        groups, errors = run_workflow(self.data if data is None else data, tool)
        return render_report(groups, errors), "\n".join(errors)

    def test_tool_errors_are_isolated(self):
        for code, category, hint in [(429, "成本受限", "12 秒"), (401, "越权拒绝", "重新登录"),
                                     (403, "越权拒绝", "品牌权限")]:
            with self.subTest(code=code):
                def tool(name, params):
                    if name == "screen_creators":
                        raise ToolError(code, retry_after=12)
                    return call_tool(name, params)

                groups, errors = run_workflow(self.data, tool)
                self.assertIn(hint, groups[category][0][2])
                self.assertIn(f"screen HTTP_{code}", "\n".join(errors))
                self.assertIn("t01", render_report(groups))
                self.assertNotIn("plan[", render_report(groups))

    def test_invalid_json_has_separate_log(self):
        with TemporaryDirectory(dir=HERE) as folder:
            scratch = Path(folder)
            source = scratch / "bad.json"
            source.write_text("{broken", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", str(HERE / "agent_bridge.py"),
                 "--fixtures", str(source), "--output-dir", folder],
                capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 2)
            self.assertEqual((scratch / "errors.log").read_text(encoding="utf-8"),
                             "fixtures JSON_PARSE_ERROR\n")

    def test_missing_project_id_does_not_create_plan_rows(self):
        report, log = self.report(self.data | {"project": {"expired": False}})
        self.assertIn("project[0] MISSING_FIELD", log)
        self.assertNotIn("plan[", report)

    def test_cli_reproducible(self):
        outputs = []
        for _ in range(2):
            with TemporaryDirectory(dir=HERE) as folder:
                subprocess.run([sys.executable, "-B", str(HERE / "agent_bridge.py"),
                                "--output-dir", folder], check=True, capture_output=True)
                outputs.append([(Path(folder) / name).read_bytes()
                                for name in ("report.md", "errors.log")])
        self.assertEqual(outputs[0], outputs[1])
        self.assertIn(b"planned", outputs[0][0])
        self.assertIn(b"MISSING_FIELD", outputs[0][1])

    def test_field_summary_and_contacts(self):
        report, log = self.report()
        self.assertIn("3 条记录或模块", report)
        self.assertIn("字段问题 4 个", report)
        self.assertEqual(log.count("creators[4]"), 2)
        for key in ("region", "follower"):
            self.assertIn("field=" + key, log)
        for value, code in [(1, "INVALID_TYPE"), ("false", "INVALID_TYPE"),
                            ("true", "INVALID_TYPE"), (None, "NULL_VALUE"), (" ", "BLANK_VALUE")]:
            self.data["creators"][3]["hasContact"] = value
            self.assertIn(code + " field=hasContact", self.report()[1])
        self.data["creators"][3]["hasContact"] = False
        self.assertNotIn("field=hasContact", self.report()[1])

    def test_metrics_even_without_filters(self):
        row = self.data["creators"][0]
        for field in ("follower", "avgViews"):
            for value in (-1, True, None, 2.5, "200", ""):
                self.assertEqual(filter_creators([row | {field: value}], {}), [])

    def test_bad_id_does_not_break_sort(self):
        for value, code in [(None, "NULL_VALUE"), ("c0A", "INVALID_FORMAT"),
                            ("c001", "INVALID_LENGTH"), ([], "INVALID_TYPE")]:
            self.data["creators"][0]["creatorId"] = value
            report, log = self.report()
            self.assertIn(code + " field=creatorId", log)
            self.assertIn("c01 / planned", report)

    def test_criteria_conflict_stops_dependents_only(self):
        for metric in ("follower", "avgViews"):
            criteria = {metric + "Min": 10, metric + "Max": 9}
            report, log = self.report(self.data | {"criteria": criteria})
            self.assertIn("INVERTED_RANGE", log)
            self.assertNotIn("plan[", report)
            self.assertIn("t01", report)

    def test_sections_absent_or_invalid(self):
        for key in ("creators", "threads", "invitationResults"):
            sample = self.data.copy()
            del sample[key]
            self.assertIn(key + " MISSING_FIELD", self.report(sample)[1])
            self.assertIn(key + " NULL_VALUE", self.report(sample | {key: None})[1])
            self.assertIn(key + " INVALID_TYPE", self.report(sample | {key: {}})[1])

    def test_tools_reject_unauthorized_fields(self):
        plan = {"projectId": "p01", "creatorIds": ["c01"]}
        for name, params in [
            ("screen_creators", {"hasContact": False}),
            ("screen_creators", {"mode": "keyword", "aiQuery": "  "}),
            ("screen_creators", {"followerMin": True}),
            ("plan_invite_batch", plan | {"email": "custom@example.invalid"}),
            ("plan_invite_batch", plan | {"creatorIds": []}),
            ("plan_invite_batch", plan | {"send": True}),
            ("draft_negotiation", {"threadId": "t01", "threadVersion": 1}),
            ("draft_negotiation", {"threadId": "t01", "idempotencyKey": "x"}),
            ("draft_negotiation", {"threadId": "t01", "guidance": "x" * 2001}),
        ]:
            with self.subTest(name=name), self.assertRaises(bridge.Invalid):
                call_tool(name, params)
        with self.assertRaises(ToolError):
            call_tool("plan_invite_batch", plan | {"projectId": "p02"})

    def test_unknown_tool_and_bad_responses(self):
        for exc, code in [(TimeoutError(), "TOOL_TIMEOUT"),
                          (json.JSONDecodeError("secret", "", 0), "JSON_PARSE_ERROR"),
                          (bridge.Invalid({"tool": "UNKNOWN_TOOL"}), "UNKNOWN_TOOL")]:
            def tool(name, params):
                if name == "screen_creators":
                    raise exc
                return call_tool(name, params)

            report, log = self.report(tool=tool)
            self.assertIn(code, log)
            self.assertIn("t01", report)
            self.assertNotIn("secret", report + log)
            if code == "UNKNOWN_TOOL":
                self.assertIn("screen / R", report.split("## 越权拒绝")[1])
        with self.assertRaises(bridge.Invalid):
            call_tool("send_invitation", {})

    def test_multiple_projects_and_duplicate_guard(self):
        report, _ = self.report()
        self.assertIn("p02 / c01 / i01 / queued", report)
        self.assertIn("p01 / c01 / planned", report)
        self.assertIn("c07 / duplicate / already_queued_or_sent", report)
        self.assertIn("需重试", report)
        self.assertIn("等待投递结果", report)
        self.assertNotIn("已发送", report)
        self.assertIn("发送 2026-12-24T08:11:00+00:00", report)
        self.assertIn("修改 未提供", report)
        del self.data["invitationResults"][0]["projectId"]
        self.assertIn("c01 / pending", self.report()[0])

    def test_history_states(self):
        for state in bridge.HISTORY:
            sample = self.data | {"project": self.data["project"] | {"historyStatus": state}}
            if state == "empty":
                sample["invitationResults"] = []
            report, _ = self.report(sample)
            self.assertIn(bridge.HISTORY[state], report)
            expected = "planned" if state in ("available", "empty") else "pending"
            self.assertIn("c01 / " + expected, report)
        del self.data["project"]["historyStatus"]
        self.assertIn("c01 / pending", self.report()[0])

    def test_time_source_and_history_conflicts(self):
        self.data["creators"][0]["dataSource"] = " "
        self.data["creators"][0]["collectedAt"] = "2026-10-01"
        sent = self.data["invitationResults"][-1]
        sent["sentAt"] = "2026-12-24T06:00:00Z"
        self.data["invitationResults"][0]["sentAt"] = "2026-12-25T00:00:00Z"
        report, log = self.report()
        for message in ("BLANK_VALUE field=dataSource", "INVALID_TIME", "TIME_ORDER", "STATUS_CONFLICT"):
            self.assertIn(message, log)
        self.assertIn("c07 / duplicate / already_queued_or_sent", report)
        self.data["invitationResults"].append(sent | {"creatorId": "c03"})
        self.assertIn("HISTORY_INCONSISTENT", self.report()[1])

    def test_alignment_by_id(self):
        a, b = {"deliverableId": "d1"}, {"deliverableId": "d2"}
        self.assertTrue(check_negotiation_items([a, b], [b, a]))
        self.assertFalse(check_negotiation_items([a, a], [a, b]))
        self.assertFalse(check_negotiation_items([a], [b]))
        self.assertFalse(check_negotiation_items([a], [{}]))

    def test_untrusted_values_stay_private(self):
        for marker in ("private@example.invalid", "mock_token_PRIVATE", "text\nINJECTED"):
            self.data["project"]["projectName"] = marker
            self.data["creators"][0]["creatorId"] = marker
            self.data["creators"][1]["dataSource"] = marker
            self.data["invitationResults"][2]["reason"] = marker
            self.data["threads"][0]["threadId"] = marker
            report, log = self.report()
            self.assertNotIn(marker, report + log)
            self.assertNotIn("INJECTED", report + log)
            self.assertNotIn("@", report + log)
            self.assertIn("UNKNOWN_REASON", log)
            self.assertIn("ref=R", log)

    def test_screen_rechecks_original_conditions(self):
        for change in ({"hasContact": False}, {"region": "CA"}, {"follower": 999},
                       {"platform": "Other"}):
            with self.subTest(change=change):
                data = json.loads(json.dumps(self.data))
                data["creators"][0].update(change)
                requests = []

                def tool(name, params):
                    if name == "screen_creators":
                        params.clear()
                        return ["c02", "c01"]
                    if name == "plan_invite_batch":
                        requests.append(list(params["creatorIds"]))
                    return call_tool(name, params)

                report, log = self.report(data, tool)
                self.assertEqual(requests, [["c01"]])
                self.assertIn("SCREEN_CRITERIA_MISMATCH", log)
                self.assertIn("c01 / planned", report)
                self.assertIn("t01", report)

    def test_screen_mixed_invalid_ids(self):
        def tool(name, params):
            if name == "screen_creators":
                return ["c01", "c01", None, "c99", "private@example.invalid"]
            return call_tool(name, params)

        report, log = self.report(tool=tool)
        self.assertIn("通过筛选 1 人", report)
        self.assertIn("可送审 1 人", report)
        self.assertIn("DUPLICATE_ID", log)
        self.assertIn("INVALID_RESPONSE", log)
        self.assertNotIn("private@", report + log)

    def test_funnel_counts(self):
        report, _ = self.report()
        self.assertIn("原始达人 6 条 → 通过筛选 4 人 → 可送审 1 人", report.split("## 可推进")[0])
        data = self.data | {"criteria": {"region": "CA"}}
        self.assertIn("通过筛选 0 人 → 可送审 0 人", self.report(data)[0])
        data = self.data | {"project": self.data["project"] | {"historyStatus": "stale"}}
        self.assertIn("通过筛选 4 人 → 可送审 0 人", self.report(data)[0])

    def test_funnel_incomplete_stages(self):
        def timeout(name, params):
            if name == "screen_creators":
                raise TimeoutError()
            return call_tool(name, params)

        self.assertIn("通过筛选 未完成 → 可送审 未完成", self.report(tool=timeout)[0])
        self.assertIn("通过筛选 4 人 → 可送审 未完成", self.report(self.data | {"project": {}})[0])

    def test_selection_independent_of_wording(self):
        original = bridge.Workflow.add

        def change_wording(instance, category, label, evidence, action):
            original(instance, category, label, evidence.replace("符合筛选条件", "通过"), action)

        with patch.object(bridge.Workflow, "add", change_wording):
            self.assertIn("c01 / planned", self.report()[0])

    def test_batch_boundaries_and_reasons(self):
        first = self.data["creators"][0]
        rows = [first | {"creatorId": str(i), "resolvedEmail": f"{i % 200}@example.invalid"}
                for i in range(1000)]
        self.assertEqual(len(plan_invite_batch(rows, self.project)), 1000)
        data = self.data | {"idProfile": "generic", "creators": rows + [first]}
        report, log = self.report(data)
        self.assertIn("INPUT_LIMIT_EXCEEDED", log)
        self.assertIn("1001", report)
        rows[-1]["resolvedEmail"] = "extra@example.invalid"
        report, log = self.report(data | {"creators": rows})
        self.assertIn("BATCH_LIMIT_EXCEEDED", log)
        self.assertIn("201", report)


if __name__ == "__main__":
    unittest.main()

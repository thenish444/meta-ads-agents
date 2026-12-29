import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meta_agents import agents
from meta_agents.approval import ApprovalQueue
from meta_agents.cli import main
from meta_agents.meta_api import MetaAdsClient
from meta_agents.models import RecommendedAction

DATA = json.loads((Path(__file__).parent.parent / "data" / "sample.json").read_text())


class TestAgents(unittest.TestCase):
    def test_all_agents_run_on_sample(self):
        results = agents.run_all(DATA)
        self.assertEqual(len(results), 11)
        for r in results:
            self.assertTrue(r.summary)

    def test_anomaly_flags_overspend_and_disapproval(self):
        r = agents.anomaly_guardrail(DATA)
        text = " ".join(f.message for f in r.findings)
        self.assertIn("disapproved", text)
        self.assertIn("daily budget", text)
        self.assertTrue(any(a.action == "pause_campaign" for a in r.actions))

    def test_funnel_math_cost_per_counselling(self):
        r = agents.lead_quality_funnel(DATA)
        broad = [f for f in r.findings if "Meta Broad" in f.message][0]
        # 300000 / 180 counselling = 1667; CPL 300; CAC 10000
        self.assertEqual(broad.evidence["cpl"], 300)
        self.assertEqual(broad.evidence["cost_per_counselling"], 1667)
        self.assertEqual(broad.evidence["cac"], 10000)
        self.assertTrue(any(a.action == "launch_clm_journey" for a in r.actions))

    def test_creative_analysis_and_fatigue(self):
        self.assertTrue(agents.creative_analysis(DATA).actions)
        fatigue = agents.creative_fatigue(DATA)
        self.assertTrue(any("UGC Hook A" in f.message for f in fatigue.findings))

    def test_audit_score_and_pruning(self):
        self.assertIn("/6", agents.account_audit(DATA).summary)
        pruning = agents.placement_audience_pruning(DATA)
        self.assertTrue(any("Audience Network" in f.message for f in pruning.findings))

    def test_budget_shift_recommended_not_executed(self):
        r = agents.budget_pacing(DATA)
        shift = [a for a in r.actions if a.action == "shift_budget"]
        self.assertTrue(shift)
        self.assertTrue(shift[0].requires_approval)

    def test_landing_qa_catches_capi_and_feed(self):
        r = agents.landing_feed_qa(DATA)
        self.assertEqual(len(r.findings), 1)
        self.assertIn("CAPI", r.findings[0].message)


class TestApprovalGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.queue = ApprovalQueue(Path(self.tmp.name) / "q.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_queue_lifecycle(self):
        item = self.queue.enqueue("test", RecommendedAction("pause_campaign", "X", "why"))
        self.assertEqual(item["status"], "pending")
        self.queue.decide(item["id"], approved=True)
        self.assertTrue(self.queue.is_approved(item["id"]))
        with self.assertRaises(ValueError):
            self.queue.decide(item["id"], approved=True)

    def test_dry_run_mutation_is_simulated(self):
        client = MetaAdsClient(dry_run=True)
        out = client.mutate("pause", "123", {}, self.queue, "nope")
        self.assertTrue(out["dry_run"])

    def test_live_mutation_blocked_without_approval(self):
        client = MetaAdsClient(access_token="t", ad_account_id="1", dry_run=False)
        with self.assertRaises(PermissionError):
            client.mutate("pause", "123", {}, self.queue, "missing", confirm=True)
        with self.assertRaises(PermissionError):
            client.mutate("pause", "123", {}, self.queue, "missing", confirm=False)


class TestCLI(unittest.TestCase):
    def test_demo_and_approvals(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = str(Path(tmp) / "q.json")
            self.assertEqual(main(["--queue", q, "demo"]), 0)
            self.assertEqual(main(["--queue", q, "approvals", "list"]), 0)
            items = ApprovalQueue(q).list("pending")
            self.assertTrue(items)
            self.assertEqual(main(["--queue", q, "approvals", "approve", items[0]["id"]]), 0)


if __name__ == "__main__":
    unittest.main()

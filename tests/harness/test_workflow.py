from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from harness.adapters import FixtureAdapter
from harness.orchestrator import Harness
from harness.contracts import HarnessError, digest, encode
from harness.store import DDL

PROJECT = {
    "schema_version": 1,
    "project_id": "saas",
    "values": {
        "product": "Review assistant",
        "goal": "qualified trials",
        "audience": "small teams",
        "price": {"amount_minor": 2000, "currency": "USD", "unit": "month"},
        "capabilities": ["draft reviews"],
    },
}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "app.sqlite"
        self.h = Harness(self.path)
        self.addCleanup(self.h.close)
        self.h.initialize(PROJECT)

    def test_full_handoff_and_selective_invalidation(self):
        self.h.start("all", goal="完整 GTM")
        for _ in range(5):
            state = self.h.step("all", FixtureAdapter())
        self.assertTrue(all(t["status"] == "succeeded" for t in state["tasks"]))
        artifacts = {a["kind"]: a for a in state["artifacts"]}
        self.assertIn(
            artifacts["launch-plan"]["id"], artifacts["experiment-plan"]["handoff_ids"]
        )
        self.assertIn(
            artifacts["pricing"]["id"], artifacts["sales-plan"]["handoff_ids"]
        )
        self.h.update({"price": {**PROJECT["values"]["price"], "amount_minor": 2500}})
        stale = {
            a["kind"]
            for a in self.h.status("all")["artifacts"]
            if a["status"] == "stale"
        }
        self.assertEqual(stale, {"pricing", "sales-plan", "experiment-plan"})
        for _ in range(3):
            state = self.h.step("all", FixtureAdapter())
        self.assertTrue(all(t["status"] == "succeeded" for t in state["tasks"]))

    def test_goal_routes_only_launch(self):
        self.h.start("channels", goal="优化渠道获客")
        state = self.h.step("channels", FixtureAdapter())
        self.assertEqual(state["plan"], ["launch"])
        self.assertEqual([item["kind"] for item in state["artifacts"]], ["launch-plan"])
        self.assertEqual(state["decisions"], [])

    def test_unclear_goal_can_be_retried_with_explicit_scope(self):
        with self.assertRaisesRegex(HarnessError, "--stages"):
            self.h.start("retry", goal="全链路，不做销售")
        self.h.start("retry", stages=["content"])
        self.assertEqual(self.h.status("retry")["plan"], ["content"])

    def test_excluded_stage_has_no_artifacts(self):
        self.h.start("narrow", goal="不要做销售，只做实验")
        state = self.h.step("narrow", FixtureAdapter())
        self.assertEqual(state["plan"], ["experiments"])
        self.assertEqual([a["kind"] for a in state["artifacts"]], ["experiment-plan"])

    def test_page_scope_survives_restart_and_never_fans_out(self):
        self.h.start("page", goal="只写落地页")
        with closing(Harness(self.path)) as other:
            other.start("page", goal="landing page only")
            state = other.step("page", FixtureAdapter())
            self.assertEqual([a["kind"] for a in state["artifacts"]], ["positioning"])
            self.assertEqual(state["history"][-1]["data"]["calls"], 1)
            self.assertEqual(state["plan"], ["content"])
            self.assertEqual(state["draft_focus"], {"content": "landing-page"})
            self.assertEqual(other.step("page", FixtureAdapter()), state)
            with self.assertRaisesRegex(HarnessError, "different plan"):
                other.start("page", stages=["content"])
            with self.assertRaisesRegex(HarnessError, "different plan"):
                other.start("page", goal="只做定价页文案")
            other.update({"price": {**PROJECT["values"]["price"], "amount_minor": 3400}})
            changed = other.step("page", FixtureAdapter())
            self.assertEqual([a["status"] for a in changed["artifacts"]], ["stale", "draft"])
            self.assertEqual(changed["history"][-1]["data"]["calls"], 1)

    def test_copy_does_not_require_price_or_capabilities(self):
        with closing(Harness(self.path.parent / "simple.sqlite")) as other:
            values = {k: PROJECT["values"][k] for k in ("product", "audience", "goal")}
            other.initialize({**PROJECT, "values": values})
            other.start("copy", goal="只写文案")
            state = other.step("copy", FixtureAdapter())
            self.assertEqual(state["tasks"][0]["status"], "succeeded")
            self.assertEqual([a["kind"] for a in state["artifacts"]], ["positioning"])
            other.start("price", goal="只做定价页文案，不做渠道")
            self.assertEqual(other.step("price", FixtureAdapter())["tasks"][0]["status"], "blocked")
            other.update({"price": PROJECT["values"]["price"]})
            self.assertEqual(other.status("copy")["tasks"][0]["status"], "queued")
            price = other.step("price", FixtureAdapter())
            self.assertEqual([a["kind"] for a in price["artifacts"]], ["pricing"])

    def test_targeted_handoff_has_one_task_and_carries_supplied_facts(self):
        self.h.start("single", "handoff", goal="landing copy")
        requests = self.h._claim("single", "handoff", False, False, preview=True)[2]
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["draft_focus"], "landing-page")
        self.assertEqual(requests[0]["context"]["price"], PROJECT["values"]["price"])
        self.assertEqual(requests[0]["context"]["capabilities"], PROJECT["values"]["capabilities"])

    def test_explicit_content_stage_keeps_complete_package(self):
        self.h.start("complete", stages=["content"])
        state = self.h.step("complete", FixtureAdapter())
        self.assertEqual(state["history"][-1]["data"]["calls"], 3)
        self.assertEqual({a["kind"] for a in state["artifacts"]}, {"positioning", "pricing", "capabilities"})

    def test_excluded_sibling_does_not_cancel_requested_draft(self):
        for run, goal, kind in [
            ("onlypage", "只写落地页，不做定价页", "positioning"),
            ("onlyprice", "只做定价页，不要落地页文案", "pricing"),
            ("english", "landing page only, no pricing page", "positioning"),
            ("aliases", "只写落地页和落地页文案", "positioning"),
        ]:
            self.h.start(run, goal=goal)
            state = self.h.step(run, FixtureAdapter())
            self.assertEqual([a["kind"] for a in state["artifacts"]], [kind])
            self.assertEqual(state["history"][-1]["data"]["calls"], 1)

    def test_explicit_conflict_never_creates_a_broader_run(self):
        for goal in ("只写落地页，不做落地页文案", "不做内容，只写落地页",
                     "内容，不做定价页", "只做定价页，不要做定价页", "不要销售，只写跟进邮件"):
            with self.subTest(goal=goal), self.assertRaises(HarnessError):
                self.h.start("conflict", goal=goal)
        self.assertIsNone(self.h.db.execute("SELECT id FROM runs WHERE id='conflict'").fetchone())

    def test_named_drafts_survive_combined_plan_and_restart(self):
        self.h.start("pair", goal="渠道和落地页")
        with closing(Harness(self.path)) as other:
            page = other.step("pair", FixtureAdapter())
            self.assertEqual(page["plan"], ["content", "launch"])
            done = other.step("pair", FixtureAdapter())
            self.assertEqual([a["kind"] for a in done["artifacts"]], ["positioning", "launch-plan"])
            self.assertEqual(done["artifacts"][1]["handoff_ids"], [done["artifacts"][0]["id"]])
            self.assertEqual(sum(event["data"].get("calls", 0) for event in done["history"]), 2)
            other.update({"price": {**PROJECT["values"]["price"], "amount_minor": 4300}})
            self.assertEqual([a["status"] for a in other.status("pair")["artifacts"]], ["stale", "stale"])

    def test_order_and_approval_survive_scoped_strategy(self):
        self.h.start("choice", goal="落地页和市场研究")
        state = self.h.step("choice", FixtureAdapter())
        self.assertEqual(state["plan"], ["strategy", "content"])
        self.assertEqual(len(state["decisions"]), 1)
        state = self.h.step("choice", FixtureAdapter())
        self.assertEqual(len(state["artifacts"]), 1)
        self.assertEqual(state["artifacts"][0]["decision_id"], state["active_decision_id"])

    def test_email_only_requires_basic_product_context(self):
        with closing(Harness(self.path.parent / "mail.sqlite")) as other:
            values = {k: PROJECT["values"][k] for k in ("product", "audience", "goal")}
            other.initialize({**PROJECT, "values": values})
            other.start("mail", goal="只写一封销售跟进邮件")
            state = other.step("mail", FixtureAdapter())
            self.assertEqual(state["tasks"][0]["status"], "succeeded")
            self.assertEqual(state["history"][-1]["data"]["calls"], 1)
            self.assertIn("Subject:", state["artifacts"][0]["markdown"])
            other.update({"capabilities": ["new feature"]})
            self.assertEqual(other.status("mail")["tasks"][0]["status"], "queued")
            other.start("sales", stages=["sales"])
            self.assertEqual(other.step("sales", FixtureAdapter())["tasks"][0]["status"], "blocked")

    def test_unpriced_email_does_not_inherit_a_pricing_page(self):
        self.h.update({"goal": "Create the pricing page. Do not mention prices in the email."})
        self.h.start("pair", goal="pricing page and follow-up email")
        self.h.step("pair", FixtureAdapter())
        request, = self.h._claim("pair", "fixture", False, False, preview=True)[2]
        self.assertNotIn("price", request["context"])
        self.assertFalse(request.get("handoffs"))
        self.h.step("pair", FixtureAdapter())
        changed = self.h.update({"price": dict(PROJECT["values"]["price"], amount_minor=2500)})
        self.assertEqual(len(changed["stale_artifact_ids"]), 1)
        self.assertEqual([t["status"] for t in self.h.status("pair")["tasks"]], ["queued", "succeeded"])

    def test_pricing_page_receives_actual_product_even_without_other_drafts(self):
        self.h.start("pricepage", "handoff", goal="只写定价页")
        req, = self.h._claim("pricepage", "handoff", False, False, preview=True)[2]
        self.assertEqual(req["context"]["product"], PROJECT["values"]["product"])
        self.assertEqual(req["context"]["price"], PROJECT["values"]["price"])

    def test_migrates_v1_and_preserves_saved_checkpoint(self):
        old = self.path.parent / "old.sqlite"
        with closing(sqlite3.connect(old)) as db, db:
            db.executescript(DDL)
            db.execute("INSERT INTO project VALUES ('old', 1)")
            db.execute("INSERT INTO runs VALUES ('old', '{}', 'fixture', NULL)")
            db.execute("INSERT INTO tasks VALUES ('old','strategy','queued',0,NULL)")
            db.execute("INSERT INTO tasks VALUES ('old','content','pending',0,NULL)")
            for field, value in PROJECT["values"].items():
                evidence = {
                    "field": field,
                    "revision": 1,
                    "source": "operator_input",
                    "sha256": digest(value),
                }
                db.execute(
                    "INSERT INTO evidence VALUES (?,1,?,?)",
                    (field, encode(value), encode(evidence)),
                )
        restored = Harness(old)
        self.addCleanup(restored.close)
        self.assertEqual(restored.status("old")["workflow_version"], 1)
        self.assertEqual(len(restored.status("old")["tasks"]), 2)


class BriefTests(unittest.TestCase):
    def test_independent_drafts_survive_reopen_and_price_change(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "runs.sqlite"
            title = "一条中文标题，最多十个字，不报价。"
            email = "Write a follow-up email with the current price."
            with closing(Harness(db)) as h:
                h.initialize(PROJECT)
                h.start("all", goal="完整 GTM")
                for _ in range(5):
                    previous = h.step("all", FixtureAdapter())
                h.start("title", goal="标题", brief=title)
                h.start("email", goal="跟进邮件", brief=email)
                self.assertEqual(h.status("all"), previous)
            with closing(Harness(db)) as h:
                for run, brief in (("title", title), ("email", email)):
                    req, = h._claim(run, "fixture", False, False, preview=True)[2]
                    self.assertEqual(req["draft_brief"], brief)
                    self.assertEqual(req["context"]["goal"], PROJECT["values"]["goal"])
                    self.assertEqual("price" in req["context"], run == "email")
                    state = h.step(run, FixtureAdapter())
                    self.assertEqual(state["draft_brief"], brief)
                self.assertEqual(h.status("all"), previous)
                h.update({"price": {**PROJECT["values"]["price"], "amount_minor": 3000}})
                self.assertEqual(h.status("title")["tasks"][0]["status"], "succeeded")
                self.assertEqual(h.status("email")["tasks"][0]["status"], "queued")
                self.assertEqual(h.status("title")["draft_brief"], title)
                h.update({"goal": "a genuinely different market objective"})
                self.assertEqual(h.status("title")["tasks"][0]["status"], "queued")

    def test_brief_is_immutable_and_scoped_to_one_draft(self):
        with TemporaryDirectory() as root, closing(Harness(Path(root) / "run.sqlite")) as h:
            h.initialize(PROJECT)
            for goal, brief in (("完整 GTM", "a"), ("标题", "  "), ("标题", "a" * 2001),
                                ("落地页和渠道", "a"), ("标题和跟进邮件", "a")):
                with self.assertRaises(HarnessError):
                    h.start("invalid", goal=goal, brief=brief)
            self.assertEqual(h.db.execute("SELECT count(*) FROM runs").fetchone()[0], 0)
            for _ in range(2):
                h.start("title", goal="标题", brief="one headline")
            with self.assertRaises(HarnessError):
                h.start("title", goal="标题", brief="two headlines")

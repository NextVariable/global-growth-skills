import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from harness.codex_host import CodexAdapter, handoff, output_schema
from harness.contracts import HarnessError


class CodexHostTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.checkout = Path(directory.name)

        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.checkout), *args], text=True)

        git("init", "-q")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        skill = self.checkout / "skills/example/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("Original pins", encoding="utf-8")
        git("add", ".")
        git("-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        revision = git("rev-parse", "HEAD").strip()
        skill.write_text("Uncommitted text", encoding="utf-8")
        self.request = {
            "stage": "strategy",
            "skill": {"revision": revision, "path": "skills/example"},
        }
        self.adapter = CodexAdapter({"strategy": self.checkout}, model="fixture-model")

    def test_claim_output_schemas_allow_only_required_draft_fields(self):
        strategy = output_schema("strategy")
        self.assertEqual(set(strategy["properties"]), set(strategy["required"]))
        self.assertIn("contract", strategy["required"])
        launch = output_schema("launch")
        self.assertEqual(set(launch["properties"]), set(launch["required"]))
        self.assertIn({"type": "null"}, launch["properties"]["constraint_refs"]["anyOf"])
        for schema in (strategy, launch):
            fields = schema["properties"]["claims"]["items"]
            self.assertEqual(set(fields["properties"]), set(fields["required"]))
            self.assertEqual(set(fields["required"]), {"source_id", "quote", "text"})

    def test_model_can_only_cite_excerpts_in_its_handoff(self):
        for stage in ("strategy", "content"):
            req = dict(self.request, stage=stage)
            _, schema, *_ = handoff(self.checkout, req)
            fields = schema["properties"]
            for key in (("claims", "citations") if stage == "strategy" else ("claims",)):
                self.assertEqual(fields[key]["maxItems"], 0)
            req["market_review"] = {
                "citation_ids": ["visible", "hidden"],
                "sources": [{"id": "visible", "capture": True, "excerpt": "Observed",
                             "status": "reviewable", "freshness": "fresh",
                             "observed_on": "2026-01-01", "valid_until": "2026-01-30"},
                            {"id": "hidden", "excerpt": "For human review only"}],
            }
            prompt, schema, *_ = handoff(self.checkout, req)
            fields = schema["properties"]
            self.assertNotIn("For human review only", prompt)
            self.assertEqual(fields["claims"]["items"]["properties"]["source_id"]["enum"], ["visible"])
            if stage == "strategy":
                self.assertEqual(fields["citations"]["items"]["enum"], ["visible"])

    def test_decision_schemas_use_the_strict_host_subset_recursively(self):
        from jsonschema import Draft202012Validator

        def visit(node):
            self.assertFalse(
                set(node) & {"$ref", "$defs", "allOf", "if", "then", "else", "not"}
            )
            if node.get("type") == "object":
                self.assertEqual(set(node["properties"]), set(node["required"]))
                self.assertIs(node["additionalProperties"], False)
                for prop in node["properties"].values():
                    visit(prop)
            for branch in node.get("anyOf", []):
                visit(branch)
            if "items" in node:
                visit(node["items"])

        for stage in ("strategy", "content", "launch", "sales", "experiments"):
            schema = output_schema(stage)
            self.assertEqual(schema["type"], "object")
            Draft202012Validator.check_schema(schema)
            visit(schema)

    def test_focused_prompt_requests_only_one_draft(self):
        self.request.update(stage="content", artifact_kind="positioning", draft_focus="landing-page")
        prompt, *_ = handoff(self.checkout, self.request)
        self.assertIn("only the requested landing-page", prompt)
        self.assertNotIn("Positioning includes", prompt)

    def test_full_workflow_attributes_the_rate_and_budget_separately(self):
        self.request.update(stage="content", artifact_kind="pricing",
                            context={"price": {"currency": "USD", "amount_minor": 1975,
                                               "unit": "seat per month"}})
        prompt, *_ = handoff(self.checkout, self.request)
        self.assertIn("Our price is 19.75 USD per seat per month", prompt)
        self.assertNotIn("Our budget is 19.75 USD", prompt)
        self.request.update(stage="strategy", context={
            "budget": {"currency": "USD", "amount_minor": 95000, "unit": "total pilot budget"},
        })
        prompt, *_ = handoff(self.checkout, self.request)
        self.assertIn("Our budget is 950 USD", prompt)
        self.assertNotIn("Our price is 950 USD", prompt)

    def test_pricing_action_does_not_repeat_the_rate(self):
        self.request.update(stage="content", artifact_kind="pricing", draft_focus="pricing-page",
                            context={"price": {"currency": "USD", "amount_minor": 1299,
                                               "unit": "seat per month"}})
        prompt, *_ = handoff(self.checkout, self.request)
        self.assertIn("Our price is 12.99 USD per seat per month", prompt)
        self.assertIn("do not repeat the amount", prompt)

    def test_draft_price_is_normalized_only_when_supplied(self):
        self.request.update(stage="content", artifact_kind="positioning", draft_focus="landing-page", context={})
        prompt, *_ = handoff(self.checkout, self.request)
        self.assertIn("Omit pricing", prompt)
        for code, value in (("USD", "12.34"), ("JPY", "1234"), ("KWD", "1.234")):
            self.request["context"]["price"] = {"currency": code, "amount_minor": 1234, "unit": "team per month"}
            prompt, *_ = handoff(self.checkout, self.request)
            self.assertIn(f"Our price is {value} {code}", prompt)
            self.assertNotIn("Omit pricing", prompt)

    def test_scoped_prompt_loads_only_relevant_pinned_references(self):
        root = self.checkout / "skills/example/references"
        root.mkdir()
        (root / "pages-and-comparisons.md").write_text("页面", encoding="utf-8")
        (root / "search-content.md").write_text("SEO", encoding="utf-8")
        (root / "discovery-and-motion.md").write_text("Sales guide", encoding="utf-8")

        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.checkout), *args], text=True)

        git("add", "skills/example/references")
        git("-c", "commit.gpgsign=false", "commit", "-qm", "references")
        self.request["skill"]["revision"] = git("rev-parse", "HEAD").strip()
        self.request.update(stage="content", artifact_kind="positioning", draft_focus="landing-page")
        prompt, _, _, selection = handoff(self.checkout, self.request)
        self.assertIn("页面", prompt)
        self.assertNotIn("SEO", prompt)
        self.assertEqual(selection["included_bytes"], len("Original pins页面".encode()))
        self.assertEqual(len(selection["omitted"]), 2)
        _, _, _, limited = handoff(self.checkout, self.request, budget=len("Original pins页面"))
        self.assertEqual(limited["included"], ["SKILL.md"])
        self.request.update(stage="sales", artifact_kind="sales-plan", draft_focus="follow-up-email")
        prompt, _, _, _ = handoff(self.checkout, self.request)
        self.assertNotIn("Sales guide", prompt)
        self.request.update(stage="content", artifact_kind="positioning", draft_focus="copy")
        _, _, _, copy_docs = handoff(self.checkout, self.request)
        self.assertEqual(copy_docs["included"], ["SKILL.md"])
        self.assertIn("one short email", prompt)
        self.assertIn("specific use case for the stated audience", prompt)
        self.assertIn("Never invent past contact", prompt)
        self.assertNotIn("页面", prompt)
        self.assertNotIn("retention.", prompt)

    def test_email_brief_controls_format_without_changing_the_project_goal(self):
        req = dict(self.request, stage="sales", artifact_kind="sales-plan",
                   draft_focus="follow-up-email", draft_brief="只写正文，不报价。",
                   context={"goal": "Qualify consulting teams"})
        prompt, _, _, selection = handoff(self.checkout, req)
        self.assertIn("Qualify consulting teams", prompt)
        self.assertIn(req["draft_brief"], prompt)
        self.assertIn("Omit the subject", prompt)
        self.assertNotIn("Write a subject", prompt)
        self.assertIn("Omit pricing", prompt)
        self.assertEqual(selection["included"], ["SKILL.md"])

    def test_reads_pinned_blob_over_worktree(self):
        prompt, schema, digest, selection = handoff(self.checkout, self.request)
        self.assertIn("Original pins", prompt)
        self.assertNotIn("Uncommitted text", prompt)
        self.assertEqual(
            schema["required"],
            [
                "recommendation",
                "contract",
                "citations",
                "claims",
                "assumptions",
                "evidence_gaps",
            ],
        )
        self.assertEqual(schema["properties"]["claims"]["items"]["properties"]["text"], {"type": "string"})
        self.assertEqual(len(digest), 64)
        self.assertEqual(selection["included"], ["SKILL.md"])
        self.assertGreater(selection["included_bytes"], 0)

    def test_focused_handoff_only_reads_selected_blobs(self):
        from harness import codex_host

        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.checkout), *args], text=True).strip()

        reference = self.checkout / "skills/example/references/extra.md"
        reference.parent.mkdir(parents=True)
        reference.write_text("Do not open me", encoding="utf-8")
        git("add", "skills/example/references/extra.md")
        git("-c", "commit.gpgsign=false", "commit", "-qm", "reference")
        pin = {"revision": git("rev-parse", "HEAD"), "path": "skills/example"}
        with patch.object(codex_host, "_git", wraps=codex_host._git) as read:
            docs, receipt = codex_host.skill_selection(self.checkout, pin, "content", focus="copy")
        self.assertEqual(docs, {"SKILL.md": "Original pins"})
        self.assertEqual(receipt["package_bytes"], len("Original pinsDo not open me"))
        self.assertEqual(receipt["omitted"], ["references/extra.md"])
        self.assertEqual([c.args[1] for c in read.call_args_list], ["ls-tree", "cat-file"])
        self.assertIn("references/extra.md", codex_host.skill_documents(self.checkout, pin))
        with patch.object(codex_host, "MAX_PACKAGE_BYTES", 15), patch.object(
            codex_host, "_git", wraps=codex_host._git
        ) as read:
            with self.assertRaises(HarnessError):
                codex_host.skill_selection(self.checkout, pin, "content", focus="copy")
        self.assertEqual([c.args[1] for c in read.call_args_list], ["ls-tree"])

    def test_document_budget_keeps_entrypoint_and_reports_omissions(self):
        reference = self.checkout / "skills/example/references/market.md"
        reference.parent.mkdir(parents=True)
        reference.write_text("Market reference", encoding="utf-8")
        def git(*args):
            return subprocess.check_output(
                ["git", "-C", str(self.checkout), *args], text=True
            )

        git("add", "skills/example/references/market.md")
        git("-c", "commit.gpgsign=false", "commit", "-qm", "reference")
        revision = git("rev-parse", "HEAD").strip()
        request = {
            "stage": "strategy",
            "skill": {"revision": revision, "path": "skills/example"},
        }
        prompt, _, _, selection = handoff(self.checkout, request, budget=0)
        self.assertIn("Original pins", prompt)
        self.assertNotIn("Market reference", prompt)
        self.assertEqual(selection["omitted"], ["references/market.md"])
        prompt, _, _, selection = handoff(self.checkout, request, budget=10)
        self.assertIn("Original pins", prompt)
        self.assertNotIn("Market reference", prompt)
        self.assertEqual(selection["omitted"], ["references/market.md"])

    def test_receipt_and_host_invocation_are_read_only(self):
        def host(args, **options):
            self.assertEqual(args[args.index("--sandbox") + 1], "read-only")
            self.assertIn("project_doc_max_bytes=0", args)
            self.assertIn("shell_snapshot", args)
            self.assertIn("mcp_servers={}", args)
            self.assertIn("shell_tool", args)
            self.assertIn('approval_policy="never"', args)
            self.assertIn("Original pins", options["input"])
            Path(args[args.index("--output-last-message") + 1]).write_text(
                '{"recommendation":"Review","citations":[]}', encoding="utf-8"
            )
            events = [
                {"type": "turn.started"},
                {"type": "turn.completed", "usage": {"input_tokens": 11}},
            ]
            return SimpleNamespace(
                returncode=0, stderr="", stdout="\n".join(map(json.dumps, events))
            )

        # The real Git pin reader is tested separately above.
        with (
            patch(
                "harness.codex_host.handoff",
                return_value=("Original pins", {}, "x", {"included": ["SKILL.md"], "omitted": [], "included_bytes": 1, "package_bytes": 1}),
            ),
            patch("harness.codex_host.subprocess.run", side_effect=host),
        ):
            self.assertEqual(self.adapter.execute(self.request)["recommendation"], "Review")
        self.assertEqual(self.adapter.last_receipt["tokens"], {"input_tokens": 11})

    def test_timeout_records_failure_without_fabricated_tokens(self):
        with (
            patch(
                "harness.codex_host.handoff",
                return_value=("input", {}, "x", {"included": ["SKILL.md"], "omitted": [], "included_bytes": 1, "package_bytes": 1}),
            ),
            patch(
                "harness.codex_host.subprocess.run",
                side_effect=subprocess.TimeoutExpired("host", 1),
            ),
        ):
            with self.assertRaisesRegex(HarnessError, "timeout"):
                self.adapter.execute(self.request)
        self.assertEqual(self.adapter.last_receipt["error_code"], "timeout")
        self.assertIsNone(self.adapter.last_receipt["tokens"])

    def test_shared_snapshot_and_legacy_checkout_resolution(self):
        from harness.pins import stage_checkouts
        from harness.registry import ROLES
        self.assertEqual(stage_checkouts(self.checkout), dict.fromkeys(ROLES, self.checkout))
        legacy = self.checkout / "pins"
        self.assertEqual(stage_checkouts(legacy), {s: legacy / s for s in ROLES})
        (legacy / "shared" / ".git").mkdir(parents=True)
        self.assertEqual(stage_checkouts(legacy), dict.fromkeys(ROLES, legacy / "shared"))

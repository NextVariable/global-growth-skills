import unittest

from harness.package import markdown, snapshot
from harness.quality import assess


def artifact(kind, markdown, **overrides):
    row = {
        "id": f"art-{kind}",
        "kind": kind,
        "status": "draft",
        "markdown": markdown,
        "claims": [],
        "assumptions": ["Pricing and capacity assumptions are unverified."],
        "evidence_audit": {"status": "verified", "evidence_gaps": []},
    }
    row.update(overrides)
    return row


def strong_state():
    audience = "indie developers"
    return {
        "run_id": "run",
        "execution": "fixture",
        "plan": {},
        "active_decision_id": "dec-1",
        "context": {
            "revision": 1,
            "values": {
                "audience": audience,
                "price": {"amount_minor": 4900, "currency": "USD"},
                "budget": {"amount_minor": 50000, "currency": "USD"},
            },
        },
        "decisions": [
            {
                "id": "dec-1",
                "recommendation": (
                    f"Enter the {audience} market with the Pro plan. Constraints: $500 budget. "
                    "Assumption: demand is unverified. Decision: validate before scaling."
                ),
            }
        ],
        "artifacts": [
            artifact(
                "positioning",
                f"Why {audience} choose Acme: value and benefit. CTA: request a demo.",
            ),
            artifact("pricing", "Price USD 49 per seat per month."),
            artifact("capabilities", "Supports import, review and export workflows."),
            artifact(
                "launch-plan",
                f"Channel: {audience} communities. Owner: growth lead. "
                f"Metric: 20 qualified teams. Budget 500 USD. "
                "Qualified teams = signups with profile / visitors.",
            ),
            artifact(
                "sales-plan",
                f"Discovery for {audience}. Activation: first review. Retention: renewal. "
                "Budget USD 500. 30-day window. Activation rate = activated / eligible.",
            ),
            artifact(
                "experiment-plan",
                f"Primary metric for {audience}: activation rate. Denominator: eligible teams. "
                "Guardrail: refund rate under 5%. Decision rule: ship above 20% else stop. "
                "14 days. Activation rate = activated teams / eligible teams. Budget USD 500.",
            ),
        ],
        "tasks": [{"status": "succeeded"}],
        "skill_pins": {},
        "history": [],
    }


class QualityTests(unittest.TestCase):
    def test_amount_minor_is_a_cap_not_a_currency_substring(self):
        state = strong_state()
        for text, expected in [
            ("Budget: 500 USD.", True), ("预算为480美元。", True),
            ("Budget $500. Subscription $1000.", True),
            ("Budget: 50000 USD.", False), ("Budget 501 USD.", False),
            ("Budget 50000 EUR.", False), ("Budget: 500 USD. Budget $550.", False),
            ("Budget: $500 per quarter.", False), ("Budget: $500 per account.", False),
            ("预算为500美元，每季度一次。", False), ("Budget: $500. Target: 8 leads per week.", True),
            ("Monthly budget: $500.", False), ("Budget: $500 EUR.", False), ("Budget $500 per month.", False),
        ]:
            with self.subTest(text=text):
                state["context"]["values"]["budget"]["unit"] = "total pilot budget"
                state["artifacts"] = [artifact("launch-plan", text)]
                result = assess(state)
                finding = next(c for c in result["consistency"] if c["check"] == "budget_respected_in_launch-plan")
                self.assertEqual(finding["ok"], expected)
                if not expected:
                    self.assertIn("budget_limit", [c["name"] for c in result["items"][-1]["checks"]])

    def test_explicit_additional_spend_counts_towards_the_cap(self):
        from harness.provenance import budget_match
        cap = dict(amount_minor=50000, currency="USD", unit="total")
        for text, ok in [
            ("Budget: $300. Additional mandatory spend: $250.", False),
            ("Budget: $300. Additional spend: $150. Extra fee: $50.", True),
            ("预算为300美元。另需支付250美元。", False),
            ("Budget: $300. Extra fee: €20.", False),
            ("Budget: $300. Extra fee: $20 per day.", False),
            ("Budget: $300. Our price is $250 per seat.", True),
        ]:
            with self.subTest(text=text):
                self.assertIs(budget_match(text, cap), ok)

    def test_setup_costs_must_fit_and_unresolved_fees_need_review(self):
        from harness.provenance import budget_match
        cap = dict(amount_minor=50000, currency="USD", unit="total")
        for suffix, allowed in [
            ("Plus a mandatory $200 setup fee.", True),
            ("Additional setup fee: $250.", False),
            ("Plus a mandatory $250 setup fee.", False),
            ("另加安装费 200 美元。", True),
            ("另加五十美元强制安装费。", False),
            ("Plus a mandatory fifty-dollar setup fee.", False),
            ("Extra fee: 20% of spend.", False),
            ("Extra fee: TBD.", False),
            ("Track feedback and referral visits.", True),
            ("No extra fees.", True),
            ("Plus a $200 fee, plus a $10 fee.", False),
            ("Additional setup fee: $200. Subscription $800.", True),
            ("Budget: $300. Plus $150 shipping and $100 setup fee.", False),
            ("Our price is $250 per seat per month.", True),
        ]:
            with self.subTest(suffix=suffix):
                self.assertIs(budget_match("Budget: $300. " + suffix, cap), allowed)

    def test_cost_checklists_are_distinct_from_unresolved_charges(self):
        from harness.provenance import budget_match
        cap = {"currency": "USD", "amount_minor": 50000, "unit": "total"}
        for extra, ok in (
            ("Confirm the customer terms covering scope, fee, deliverable and dates.", True),
            ("Confirm scope, fee, and timing. Mandatory setup fee: TBD.", False),
            ("Review scope, fee, $90.", False),
            ("Additional fee, TBD.", False),
            ("Do not convert the seat rate into a per-invoice fee.", True),
            ("Do not quote a fee. An extra setup fee applies.", False),
            ("Do not advertise the mandatory fee.", False),
            ("Do not quote a fee but add a $50 fee.", False),
        ):
            with self.subTest(extra=extra):
                self.assertIs(budget_match("Our budget is 500 USD.\n" + extra, cap), ok)

    def test_formula_alone_is_not_a_forecast_or_a_quantified_target(self):
        from harness.research import prose_review
        from harness.quality import _metrics
        line = "**Forecast expenditure formula** = base spend + mandatory extras."
        self.assertNotIn("forecast_in_prose", prose_review(line))
        for prose in ("Forecast expenditure formula = 900 USD.", line + "\nForecast sales will double.",
                      "We forecast an increase.", "Forecast revenue formula = sales + 50%."):
            self.assertIn("forecast_in_prose", prose_review(prose))
        for formula in ("Paid-use rate would be N ÷ D × 100%.", "**Paid use** = buyers / eligible"):
            checks = {item["name"]: item["ok"] for item in _metrics("launch-plan", formula)}
            self.assertTrue(checks["metric_formula"])
            self.assertFalse(checks["quantified_target"])
        self.assertTrue(_metrics("launch-plan", "Target: 100% retention.")[0]["ok"])

    def test_internal_controls_do_not_substitute_for_market_evidence(self):
        from harness.research import prose_review
        for text in ("Apply exclusions according to the approved rules.",
                     "Apply refunds according to our internal policy.",
                     "Forecast total expenditure = obligations + future costs.",
                     "| Exposure | Commitments and incremental forecast | Pause if uncertain |"):
            self.assertEqual(prose_review(text), [], text)
        for text in ("According to the market survey, demand grew.",
                     "According to our approved rules, the forecast is high.",
                     "Forecast sales will rise.", "Forecast sales = 500 teams.",
                     "| Forecast | 200 teams |", "Forecast revenue will double."):
            self.assertTrue(prose_review(text), text)

    def test_customer_rate_warnings_do_not_increase_the_operating_budget(self):
        from harness.provenance import budget_match
        cap = {"currency": "USD", "amount_minor": 50000, "unit": "total"}
        for extra, ok in (
            ("Keep the seat price separate from any unconfirmed service fee.", True),
            ("Our price excludes a mandatory onboarding fee.", False),
            ("Our price excludes a fee of $100.", False),
            ("An unconfirmed service fee is payable.", False),
        ):
            with self.subTest(extra=extra):
                self.assertIs(budget_match("Our budget is 500 USD.\n" + extra, cap), ok)

    def test_unpriced_charge_on_the_same_line(self):
        from harness.provenance import budget_match
        cap = dict(amount_minor=50000, currency="USD", unit="total")
        self.assertFalse(budget_match("Budget: $500 plus a mandatory fifty-dollar setup fee.", cap))

    def test_budget_description_is_not_a_recurring_rate(self):
        from harness.provenance import budget_match
        cap = {"amount_minor": 50000, "currency": "USD", "unit": "paid promotion for the proposed pilot"}
        self.assertTrue(budget_match("Budget: 500 USD", cap))
        self.assertFalse(budget_match("Budget: 300 USD. Budget: 400 USD.", cap))
        self.assertTrue(budget_match("Budget: 500 USD per quarter", dict(cap, unit="quarter")))
        self.assertFalse(budget_match("Budget: 500 USD per month", dict(cap, unit="quarter")))
        self.assertTrue(budget_match("Budget: $400 per team per quarter", dict(cap, unit="team per quarter")))

    def test_budget_precision_and_no_unrelated_currency_credit(self):
        from harness.provenance import budget_match
        for value, code, valid, excess in [
            (0, "USD", "Budget: 0 USD", "Budget: 0.01 USD"),
            (850, "JPY", "Budget: 850 JPY", "Budget: 851 JPY"),
            (1250, "KWD", "Budget: 1.250 KWD", "Budget: 1.251 KWD"),
        ]:
            budget = dict(amount_minor=value, currency=code, unit="total")
            self.assertTrue(budget_match(valid, budget))
            self.assertFalse(budget_match(excess, budget))
            self.assertIsNone(budget_match("A product price of 10 USD.", budget))

    def test_focused_price_consistency_requires_the_correct_amount_and_currency(self):
        state = strong_state()
        state["draft_focus"] = {"content": "pricing-page"}
        for text, valid in [("USD 49", True), ("49 USD", True), ("$49", True), ("49 EUR", False),
                            ("USD 99", False), ("USD 49 or USD 35", False), ("USD", False)]:
            with self.subTest(text=text):
                state["artifacts"] = [artifact("pricing", text)]
                checks = assess(state)["consistency"]
                self.assertEqual(checks[0]["ok"], valid)

    def test_landing_page_checks_the_page_instead_of_strategy_keywords(self):
        state = strong_state()
        state["draft_focus"] = {"content": "landing-page"}
        state["artifacts"][0]["markdown"] = "# Export logs\n\nFor indie developers. Request trial access."
        item = next(i for i in assess(state)["items"] if i["kind"] == "positioning")
        self.assertTrue(all(c["ok"] for c in item["checks"]))
        state["artifacts"][0]["markdown"] = "For indie developers."
        item = next(i for i in assess(state)["items"] if i["kind"] == "positioning")
        self.assertEqual({c["name"] for c in item["checks"] if not c["ok"]}, {"headline", "call_to_action"})

    def test_specific_audience_is_not_an_action(self):
        state = strong_state()
        state["draft_focus"] = {"content": "landing-page"}
        state["context"]["values"]["audience"] = "two-person bookkeeping firms"
        state["artifacts"] = [artifact("positioning", "# Review together\nFor your two-person bookkeeping firm.")]
        for action, expected in [("", False), ("Request a sample CSV", True), ("Book a demo", True)]:
            state["artifacts"][0]["markdown"] = "# Review together\nFor your two-person bookkeeping firm. " + action
            item = next(i for i in assess(state)["items"] if i["kind"] == "positioning")
            checks = {c["name"]: c["ok"] for c in item["checks"]}
            self.assertTrue(checks["audience"])
            self.assertEqual(checks["call_to_action"], expected)

    def test_email_rubric_does_not_demand_an_entire_sales_plan(self):
        state = strong_state()
        state["draft_focus"] = {"sales": "follow-up-email"}
        message = next(a for a in state["artifacts"] if a["kind"] == "sales-plan")
        message["markdown"] = "Subject: Trial feedback\n\nWould a walkthrough help your team?"
        result = assess(state)
        email = next(item for item in result["items"] if item["kind"] == "sales-plan")
        checks = {item["name"]: item["ok"] for item in email["checks"]}
        self.assertTrue(checks["subject"] and checks["next_step"])
        self.assertIn("evidence_gate", checks)
        self.assertTrue({"metric_formula", "activation", "retention"}.isdisjoint(checks))

    def test_strong_package_passes_structural_checks(self):
        quality = assess(strong_state())
        self.assertEqual(quality["status"], "pass", quality)
        self.assertEqual(quality["score"], 100)
        self.assertTrue(all(item["checks"] for item in quality["items"]))
        self.assertTrue(all(finding["ok"] for finding in quality["consistency"]))

    def test_weak_package_fails_and_names_missing_elements(self):
        state = strong_state()
        state["decisions"][0]["recommendation"] = "We will try something."
        state["artifacts"] = [artifact("experiment-plan", "We will test stuff.")]
        quality = assess(state)
        self.assertEqual(quality["status"], "fail")
        missing = {
            check["name"]
            for item in quality["items"]
            for check in item["checks"]
            if not check["ok"]
        }
        self.assertIn("decision", missing)
        self.assertIn("guardrail", missing)
        self.assertIn("decision_rule", missing)

    def test_missing_claims_block_review_readiness(self):
        state = strong_state()
        state["artifacts"][0]["evidence_audit"] = {
            "status": "missing_claims",
            "evidence_gaps": ["No structured claim uses eligible sources."],
        }
        package = snapshot(state, [])
        self.assertEqual(package["status"], "incomplete_evidence")
        self.assertTrue(
            any(item["evidence_status"] == "missing_claims" for item in package["quality"]["items"])
        )

    def test_verbatim_only_claims_require_evidence_review(self):
        state = strong_state()
        state["artifacts"][0]["evidence_audit"] = {
            "status": "needs_review",
            "evidence_gaps": ["Verbatim quotes without confirmed semantic support: clm-1"],
            "claims": [{"support": "excerpt_fragment", "semantic_support": "unverified"}],
        }
        package = snapshot(state, [])
        self.assertEqual(package["status"], "needs_evidence_review")
        self.assertEqual(
            [item for item in package["claim_audit"] if item["semantic_support"]][0][
                "semantic_support"
            ],
            ["unverified"],
        )
        self.assertTrue(
            any(
                item["evidence_status"] == "needs_review" and item["status"] == "warn"
                for item in package["quality"]["items"]
            )
        )

    def test_export_escapes_model_gaps_and_preserves_currency_units(self):
        state = strong_state()
        state["context"]["project_id"] = "test"
        state["tasks"][0]["stage"] = "strategy"
        state["context"]["values"]["budget"] = {"currency": "JPY", "amount_minor": 1200}
        state["artifacts"][0]["evidence_gaps"] = [
            "![attachment](https://example.com/image)"
        ]
        rendered = markdown(snapshot(state, []))
        self.assertNotIn("![attachment]", rendered)
        self.assertIn("JPY 1,200 minor units", rendered)

    def test_rejected_claims_require_evidence_review(self):
        state = strong_state()
        state["artifacts"][0]["evidence_audit"] = {
            "status": "unsupported_claims",
            "evidence_gaps": ["Claims rejected by semantic review: clm-1"],
            "claims": [{"support": "excerpt_fragment", "semantic_support": "rejected"}],
        }
        package = snapshot(state, [])
        self.assertEqual(package["status"], "needs_evidence_review")


if __name__ == "__main__":
    unittest.main()

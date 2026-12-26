"""Handoff regressions use real planning, evidence and quality checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.orchestrator import Harness
from harness.package import snapshot
from harness.provenance import price_match


PRICE = {"amount_minor": 1299, "currency": "USD", "unit": "seat per month"}


class Draft:
    execution = "handoff"

    def __init__(self, text):
        self.text = text

    def execute(self, request):
        return {"kind": request["artifact_kind"], "markdown": self.text}


def review(text, goal="pricing page", brief="State our exact price."):
    with TemporaryDirectory() as root:
        host = Harness(Path(root) / "review.sqlite")
        try:
            host.initialize({"project_id": "demo", "schema_version": 1, "values": {
                "product": "Desk", "goal": brief, "audience": "support managers",
                "price": PRICE, "capabilities": ["manually flag duplicate support tickets"],
            }})
            host.start("check", execution="handoff", goal=goal)
            return snapshot(host.step("check", Draft(text)), [])
        finally:
            host.close()


class FocusedReview(unittest.TestCase):
    def test_own_price_card_requires_an_exact_product_and_one_rate(self):
        line = "**$12.99 USD per seat per month**"
        self.assertEqual(review("# Desk pricing\n\n" + line)["status"], "ready_for_internal_review")
        for body in ("# Other pricing\n" + line, "# Desk\nCompetitor:\n" + line,
                     "# Desk\n" + line + "\n" + line,
                     "# Desk\n**$12.99 USD per company per month**"):
            with self.subTest(body=body):
                self.assertNotEqual(review(body)["status"], "ready_for_internal_review")

    def test_threshold_must_be_approved_and_exact(self):
        from harness.provenance import classify
        facts = [{"kind": "number", "field": "target_value", "unit": "%", "value": 15, "label": "goal"}]
        for text, approved in [("Our approved threshold is 15%.", True),
                               ("Our approved threshold is 25%.", False),
                               ("The unapproved threshold is 15%.", False),
                               ("Not approved threshold is 15%.", False),
                               ("The target is 15% but was not approved.", False),
                               ("The competitor approved a threshold of 15%.", False),
                               ("Observed conversion is 15%.", False)]:
            result = classify(text, ["percentage_claim_in_prose"], facts)
            self.assertEqual(bool(result["operator_input"]), approved)

    def test_conflicting_currency_does_not_inherit_operator_evidence(self):
        from harness.provenance import classify, internal_facts
        facts = internal_facts({"price": PRICE})
        for text in ("Our price is USD 12.99 EUR.", "Our price is USD 12.99k."):
            result = classify(text, ["price_in_prose"], facts)
            self.assertFalse(result["operator_input"])
            self.assertTrue(result["external_flags"])

    def test_monthly_cost_call_to_action_is_not_a_second_quote(self):
        body = "Our price is 12.99 USD per seat per month.\nEstimate your monthly cost."
        self.assertTrue(price_match(body, PRICE))
        self.assertFalse(price_match(body + " Multiply 12.99 USD by your seat count.", PRICE))

    def test_malformed_rates_are_sent_to_review(self):
        for text in ("USD 12.99 EUR per seat per month", "USD 12.99k per seat per month",
                     "-$12.99 per seat per month", "$12.99/seat/month\nActually per year."):
            with self.subTest(text=text):
                self.assertFalse(price_match(text, PRICE))

    def test_followup_cannot_redefine_a_quote_or_add_an_unverified_discount(self):
        quote = "Our price is 12.99 USD per seat per month.\n"
        for amendment in ("Actually per user.", "Actually per quarter.", "更正为每季度收费。",
                          "Optional 15% discount available.", "Save 10% today."):
            with self.subTest(amendment=amendment):
                self.assertNotEqual(review(quote + amendment)["status"], "ready_for_internal_review")
        self.assertTrue(price_match(quote + "Billed annually.", PRICE))
        self.assertTrue(price_match("USD 12.99 per seat quarterly", dict(PRICE, unit="seat per quarter")))

    def test_explicit_copy_limits_and_distinct_variants(self):
        for brief, text in [
            ("给两条标题，每条8字以内", "第一条\n这条标题已经超过八字"),
            ("Two headlines, at most 3 words each", "One two three four\nTwo"),
            ("给两条不同的中文标题", "甲乙\n甲乙"),
        ]:
            with self.subTest(brief=brief):
                self.assertEqual(review(text, "copy", brief)["status"], "needs_quality_review")
        self.assertEqual(review("一二三四五六七八\n二", "copy", "给两条标题，每条8字以内")["quality"]["status"], "pass")

    def test_chinese_audience_in_running_text(self):
        from harness.quality import assess
        state = {"decisions": [], "draft_focus": {"sales": "follow-up-email"},
                 "context": {"values": {"audience": "小型会计团队"}},
                 "artifacts": [{"kind": "sales-plan", "status": "draft",
                                "markdown": "主题：导出\n您好！小型会计团队可用此功能。需要演示吗？"}]}
        self.assertTrue(assess(state)["consistency"][0]["ok"])
        state["context"]["values"]["audience"] = "餐饮连锁团队"
        self.assertFalse(assess(state)["consistency"][0]["ok"])

    def test_only_check_requested_headline_count(self):
        for brief, text, ok in [
            ("给两条标题，每条最多8字，不加标点", "一条", False),
            ("给两条标题，每条最多8字，不加标点", "一条\n第二条", True),
            ("Two headlines, one per line", "Just one", False),
            ("给两个按钮文案，一行一个", "立即导出", False),
            ("给两个按钮文案，一行一个", "立即导出\n下载文件", True),
            ("Two button labels, one per line", "Export", False),
            ("Two button labels on the same line", "Get started / Learn more", True),
            ("给两条不同的中文标题", "只有一条", False),
            ("A headline and one supporting sentence.", "Headline\nSupporting copy.", True),
        ]:
            with self.subTest(brief=brief, text=text):
                result = review(text, "copy", brief)
                self.assertEqual(result["status"] == "ready_for_internal_review", ok)

    def test_unit_and_period(self):
        for text in ("$12.99 per seat /mo", "$12.99/seat/month", "USD 12.99 per seat per month, billed annually",
                     "$12.99 monthly for each seat", "本产品定价为 12.99 美元，每席每月。",
                     "本产品定价为 12.99 USD／席位／月。", "12.99 USD per seat monthly"):
            with self.subTest(text=text):
                self.assertIs(price_match(text, PRICE), True)
        for text in ("$12.99 EUR per seat per month", "$12.99 per team per month", "12.99 USD/seat/year", "$12.99 per month",
                     "12.99 USD", "$12.99 per seat per month. Actual rate is per year.", "12.99 USD／席位／年",
                     "本产品定价为 12.99 美元，每席每年。", "$12.99 per seat per month or $12.99/year",
                     "USD 12.99 per seat per month and EUR 12.99 per seat per month"):
            with self.subTest(text=text):
                self.assertIs(price_match(text, PRICE), False)
        self.assertIsNone(price_match("Contact sales", PRICE))

    def test_other_units(self):
        jpy = {"amount_minor": 2500, "currency": "JPY", "unit": "studio per year"}
        self.assertTrue(price_match("JPY 2,500 per studio annually", jpy))
        self.assertFalse(price_match("JPY 2,500/studio/month", jpy))
        self.assertTrue(price_match("USD 12.99 per API call", dict(PRICE, unit="API call")))
        self.assertFalse(price_match("USD 12.99 per API key", dict(PRICE, unit="API call")))

    def test_unsafe_pricing_never_reaches_ready(self):
        for text in ("Our price is 12.99 USD per company per month.", "Our price is 12.99 USD.",
                     "Our price is 12.99 USD per seat per year.", "Contact sales for pricing."):
            with self.subTest(text=text):
                self.assertNotEqual(review(text)["status"], "ready_for_internal_review")
        self.assertEqual(review("Our price is 12.99 USD per seat per month.")["status"],
                         "ready_for_internal_review")

    def test_resumed_email_cannot_reuse_an_obsolete_rate(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "mail.sqlite"
            host = Harness(db)
            draft = Draft("Subject: Demo\n\nFor dental teams. Our price is 12.99 USD per seat per month. Demo?")
            try:
                host.initialize({"project_id": "desk", "schema_version": 1, "values": {
                    "product": "Desk", "goal": "Offer a demo", "audience": "dental teams",
                    "price": PRICE, "capabilities": ["list unconfirmed appointments"],
                }})
                host.start("mail", execution="handoff", goal="follow-up email")
                self.assertEqual(snapshot(host.step("mail", draft), [])["status"], "ready_for_internal_review")
            finally:
                host.close()
            host = Harness(db)
            try:
                host.update({"price": dict(PRICE, unit="studio per year")})
                self.assertEqual(host.status("mail")["tasks"][0]["status"], "queued")
                self.assertEqual(snapshot(host.step("mail", draft), [])["status"], "needs_quality_review")
            finally:
                host.close()

    def test_multi_stage_explicit_quote_does_not_match_budget(self):
        from harness.quality import assess
        state = {
            "active_decision_id": None, "decisions": [],
            "context": {"values": {"price": PRICE}},
            "artifacts": [{"kind": "sales-plan", "status": "draft",
                           "markdown": "Budget 300 USD.\nOur price is 12.99 USD per seat per year."}],
        }
        self.assertFalse(assess(state)["consistency"][0]["ok"])
        state["artifacts"][0]["markdown"] = "Budget 300 USD.\nOur price is 12.99 USD per seat per month."
        self.assertTrue(assess(state)["consistency"][0]["ok"])

    def test_per_line_limit_is_not_a_combined_budget(self):
        brief = "给两条标题，每条最多8字，不加标点"
        self.assertEqual(review("手动标记重复工单\n重复工单人工标记", "标题", brief)["status"],
                         "ready_for_internal_review")
        self.assertEqual(review("手动标记重复工单\n手动标记重复客服工单", "标题", brief)["status"],
                         "needs_quality_review")

    def test_title_does_not_need_positioning_or_visible_assumptions(self):
        brief = "Only a Chinese headline of at most 15 characters. No punctuation or explanation."
        result = review("手动标记重复客服工单", "copy", brief)
        self.assertEqual(result["quality"]["status"], "pass")
        for text in ("标记重复工单。", "重复工单管理系统的人工标记与审核处理工具", "标题\n第二行"):
            with self.subTest(text=text):
                self.assertEqual(review(text, "copy", brief)["status"], "needs_quality_review")
        self.assertEqual(review("简明文案。\n第二段。", "copy", "写两段介绍")["status"],
                         "ready_for_internal_review")

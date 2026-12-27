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


def review(text, goal="pricing page", brief="State our exact price.", capabilities=None):
    with TemporaryDirectory() as root:
        host = Harness(Path(root) / "review.sqlite")
        try:
            host.initialize({"project_id": "demo", "schema_version": 1, "values": {
                "product": "Desk", "goal": brief, "audience": "support managers",
                "price": PRICE, "capabilities": capabilities or ["manually flag duplicate support tickets"],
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

    def test_unverified_promotions_are_not_approved_by_matching_price(self):
        price = "Our price is 12.99 USD per seat per month."
        for offer in ("First year free.", "Enjoy a free trial.", "Buy ten seats and get five free.",
                      "首年免费。", "免费试用。", "买三送一。",
                      "Your first month is on us.", "We waive the fee for the first billing cycle.",
                      "首个账期由我们买单。", "Try it for thirty days at no cost.",
                      "The activation fee is waived.", "Try it at **zero cost**.",
                      "Start at no charge.", "首月免单。", "免收首月服务费。", "首期不收费。"):
            with self.subTest(offer=offer):
                pkg = review(price + "\n" + offer)
                self.assertEqual(pkg["status"], "needs_quality_review")
                self.assertIn("commercial_terms", [c["name"] for c in pkg["quality"]["items"][0]["checks"]])
        for limits in ("No free trial.", "不提供免费试用。", "We do not waive fees.",
                       "Setup fees are not waived.", "No fee waiver.", "不减免服务费。",
                       "You can rely on us.", "There is no cost estimate yet."):
            self.assertEqual(review(price + "\n" + limits)["status"], "ready_for_internal_review")

    def test_prohibition_lists_do_not_grant_permission_for_a_later_offer(self):
        price = "Our price is 12.99 USD per seat per month. "
        for text, ok in (
            ("Do not imply immediate availability, free trials or discounts.", True),
            ("No free trials, discounts or guaranteed savings are approved.", True),
            ("不提供免费试用、折扣或退款。", True),
            ("Do not promise discounts, but the first month is on us.", False),
            ("No discounts, try it at no cost.", False),
            ("No sign-up required, free trial.", False),
            ("First month is on us when you sign up.", False),
            ("Our focus is on US agencies.", True),
            ("Do not imply free trials or discounts. We waive the activation fee.", False),
            ("不提供免费试用，但首月免单。", False),
        ):
            with self.subTest(text=text):
                result = review(price + text)
                self.assertEqual(result["status"] == "ready_for_internal_review", ok)

    def test_full_workflow_checks_customer_promises_without_flagging_internal_metrics(self):
        from harness.quality import assess
        state = {
            "active_decision_id": None, "decisions": [],
            "context": {"values": {"price": PRICE}},
            "artifacts": [{"kind": kind, "status": "draft", "markdown": text} for kind, text in (
                ("pricing", "Our price is 12.99 USD per seat per month. 首月免单。"),
                ("positioning", "Your first month is on us."),
                ("experiment-plan", "Guardrail: monitor refund rate."),
            )],
        }
        items = assess(state)["items"]
        flagged = [i["kind"] for i in items if any(c["name"] == "commercial_terms" for c in i["checks"])]
        self.assertEqual(flagged, ["pricing", "positioning"])

    def test_language_and_unverified_automation_in_copy(self):
        brief = "两条中文标题，每条最多8字，不加标点"
        for text in ("自动处理工单\n一键自动退款", "手工标记\nRefund"):
            self.assertEqual(review(text, "copy", brief)["status"], "needs_quality_review")
        self.assertEqual(review("标记重复工单\n人工标记工单", "copy", brief)["status"],
                         "ready_for_internal_review")

    def test_unpriced_copy_survives_rate_update_but_not_capability_change(self):
        with TemporaryDirectory() as root:
            db = Path(root) / "copy.sqlite"
            host = Harness(db)
            try:
                host.initialize({"project_id": "desk", "schema_version": 1, "values": {
                    "product": "Desk", "audience": "support teams", "price": PRICE,
                    "goal": "Write one headline without any mention of price.",
                    "capabilities": ["manually flag duplicate tickets"],
                }})
                host.start("title", "handoff", goal="copy")
                request, = host._claim("title", "handoff", False, False, preview=True)[2]
                self.assertNotIn("price", request["context"])
                host.step("title", Draft("Flag duplicate tickets by hand"))
            finally:
                host.close()
            host = Harness(db)
            try:
                self.assertFalse(host.update({"price": dict(PRICE, amount_minor=1599)})["stale_artifact_ids"])
                self.assertEqual(host.status("title")["tasks"][0]["status"], "succeeded")
                self.assertTrue(host.update({"capabilities": ["export tickets"]})["stale_artifact_ids"])
            finally:
                host.close()

    def test_explicit_no_quote_omits_rates_from_other_drafts_and_updates(self):
        for goal, brief in (("landing page", "Landing page without pricing."),
                            ("follow-up email", "Do not mention prices. Offer a demo."),
                            ("follow-up email", "写一封跟进邮件，不提价格。"),
                            ("follow-up email", "Do not mention prices in this email."),
                            ("follow-up email", "Do not mention prices or claim a prior meeting."),
                            ("follow-up email", "写一封邮件，不要带价格。")):
            with self.subTest(goal=goal, brief=brief), TemporaryDirectory() as root:
                host = Harness(Path(root) / "omit.sqlite")
                try:
                    host.initialize({"project_id": "desk", "schema_version": 1, "values": {
                        "product": "Desk", "audience": "support teams", "price": PRICE,
                        "goal": brief, "capabilities": ["mark tickets"],
                    }})
                    host.start("draft", "handoff", goal=goal)
                    request, = host._claim("draft", "handoff", False, False, preview=True)[2]
                    self.assertNotIn("price", request["context"])
                    self.assertNotIn("price", {ref["field"] for ref in request["evidence"]})
                    host.step("draft", Draft("Subject: Desk\nSupport teams can mark tickets. Book a demo?"))
                    self.assertFalse(host.update({"price": dict(PRICE, amount_minor=1799)})["stale_artifact_ids"])
                    self.assertEqual(host.status("draft")["tasks"][0]["status"], "succeeded")
                    self.assertTrue(host.update({"goal": "Mention our price."})["stale_artifact_ids"])
                    updated, = host._claim("draft", "handoff", False, False, preview=True)[2]
                    self.assertEqual(updated["context"]["price"]["amount_minor"], 1799)
                finally:
                    host.close()

    def test_no_price_increase_is_not_a_request_to_hide_prices(self):
        result = review("Our price is 12.99 USD per seat per month.", "copy",
                        "Write one headline with our price. No price increases.")
        self.assertEqual(result["status"], "ready_for_internal_review")

    def test_unrequested_price_is_flagged_even_if_rate_is_correct(self):
        result = review("Our price is 12.99 USD per seat per month.", "follow-up email",
                        "Do not mention the price.")
        self.assertIn("omit_price", {c["name"] for c in result["quality"]["items"][0]["checks"] if not c["ok"]})

    def test_exact_length_is_not_an_upper_bound(self):
        brief = "给两条不同的中文按钮文案，每行一条，每条恰好六个汉字。"
        for text, ok in (("查看工单详情\n浏览工单列表", True),
                         ("查看工单\n浏览工单列表", False),
                         ("查看工单详情\n浏览工单列表页", False),
                         ("查看工单详情\n浏览A单列表", False)):
            with self.subTest(text=text):
                self.assertEqual(review(text, "copy", brief)["status"] == "ready_for_internal_review", ok)

    def test_total_length_applies_to_an_email_without_treating_the_subject_as_the_whole_email(self):
        body = "Subject: Demo\n\nSupport managers can mark tickets manually. Book a demo?"
        self.assertEqual(len(body.split()), 11)
        for brief, ok in (("Write an email under 11 words in total.", False),
                          ("Write an email under 12 words.", True),
                          ("Use 11 words or fewer.", True),
                          ("Use 10 words or fewer.", False),
                          ("只写邮件，最多10个英文单词。", False),
                          ("Write an email with a subject under 5 words.", True)):
            with self.subTest(brief=brief):
                package = review(body, "follow-up email", brief)
                self.assertEqual(package["status"] == "ready_for_internal_review", ok)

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

    def test_specific_capability_does_not_approve_unrelated_automation(self):
        caps = ["自动标记工单"]
        for text, ok in (("自动标记工单", True), ("自动关闭工单", False),
                         ("自动标记工单，自动关闭工单", False)):
            with self.subTest(text=text):
                result = review(text, "copy", "只写一句产品介绍", caps)
                self.assertEqual(result["status"] == "ready_for_internal_review", ok)

    def test_chinese_per_line_limits_and_explicit_alphabet(self):
        brief = "给两句独立的中文标题，每句至多7个汉字，每行一句，不加标点"
        good = "手动导出对账单\n导出账单备查"
        self.assertEqual(review(good, "copy", brief)["status"], "ready_for_internal_review")
        for text in (good + "和核算", "导出数据"):
            with self.subTest(text=text):
                self.assertEqual(review(text, "copy", brief)["status"], "needs_quality_review")
        brief = "给两条互不相同的中文按钮文案，每行一条，每条不超过5个汉字，不能用数字、标点或英文"
        for text in ("预览缺货单\n查看缺货项", "预览缺货单\n查看缺货清单",
                     "查看A单\n查看缺货项", "查看清单\n查看清单"):
            with self.subTest(text=text):
                self.assertEqual(review(text, "copy", brief)["status"] == "ready_for_internal_review",
                                 text == "预览缺货单\n查看缺货项")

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

    def test_run_brief_used_in_review_and_report_only_for_its_draft(self):
        from harness.package import markdown
        from contextlib import closing
        with TemporaryDirectory() as root, closing(Harness(Path(root) / "run.sqlite")) as h:
            h.initialize({"schema_version": 1, "project_id": "device", "values": {
                "product": "Recorder", "audience": "sales teams", "goal": "validate paid use",
                "price": PRICE,
            }})
            brief = "一条中文标题，最多六个字，必须包含「录音」，不报价。"
            h.start("title", "handoff", goal="标题", brief=brief)
            p = snapshot(h.step("title", Draft("会议记录一直在身边")), [])
            self.assertEqual(p["status"], "needs_quality_review")
            self.assertIn(brief, markdown(p))
            self.assertNotIn(brief, markdown(p, concise=True))
            self.assertEqual({c["name"] for c in p["quality"]["items"][0]["checks"] if not c["ok"]},
                             {"required_literal", "character_limit"})
            h.start("second", "handoff", goal="标题", brief=brief)
            p = snapshot(h.step("second", Draft("随手录音")), [])
            self.assertEqual(p["status"], "ready_for_internal_review")

    def test_no_quote_and_implied_promotions(self):
        for brief in ("不报价", "不要报价。", "暂不报价，请约演示。", "Do not quote a price."):
            p = review("Our price is 12.99 USD per seat per month.", "跟进邮件", brief)
            self.assertIn("omit_price", [c["name"] for c in p["quality"]["items"][0]["checks"] if not c["ok"]])
        for claim in ("首月零元试用", "团队专享终身免订阅费", "一次买断终身可用"):
            self.assertEqual(review(claim, "标题", "不要承诺优惠")["status"], "needs_quality_review")
        self.assertEqual(review("不提供零元试用", "标题", "说明限制")["status"], "ready_for_internal_review")

    def test_body_only_respects_explicit_format(self):
        body = "Support managers can flag tickets manually. Book a demo?"
        for brief in ("只写英文邮件正文，不要主题。", "Body only."):
            p = review(body, "跟进邮件", brief)
            self.assertEqual(p["quality"]["items"][0]["status"], "pass")
            p = review("Subject: Demo\n" + body, "跟进邮件", brief)
            self.assertEqual(p["status"], "needs_quality_review")

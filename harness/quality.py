"""Deterministic quality checks for GTM package deliverables."""

from collections import Counter
import re

from .planning import body_only, omit_price
from .provenance import MONEY_PATTERN, budget_match, format_money, price_match

AUDIENCE = r"(?:team|founder|developer|buyer|customer|audience|workers?|professionals?|consumers?|households?|团队|开发者|客户|用户)"
CALL_TO_ACTION = (
    r"\b(?:CTA|call to action|sign up|start|book|register|download|try|"
    r"request (?:\w+ )?(?:access|sample|demo|quote))\b|预约|注册|开始|试用|申请|下载|索取"
)

CHECKS = {
    "strategy": {
        "market_or_icp": r"(?:ICP|segment|audience|market|customer|buyer|teams?|founders?|users?|workers?|professionals?|consumers?|households?|B2B|B2C|SaaS|市场|细分|客户)",
        "constraints": r"(?:constraint|budget|limit|assumption|约束|预算|限制|假设)",
        "decision": r"(?:recommend|decision|choose|enter|recommendation|建议|决策|选择)",
    },
    "positioning": {
        "value_proposition": r"(?:value|benefit|why|outcome|价值|收益|为什么)",
        "audience": AUDIENCE,
        "call_to_action": CALL_TO_ACTION,
    },
    "landing-page": {
        "headline": r"(?m)^#{1,2}\s+\S+",
        "audience": AUDIENCE,
        "call_to_action": CALL_TO_ACTION,
    },
    "pricing": {
        "price": r"(?:price|pricing|USD|EUR|GBP|CNY|\$|€|£|¥|价格|定价)",
    },
    "capabilities": {
        "capabilities": r"(?:support|capabilit|feature|workflow|支持|能力|功能)",
    },
    "launch": {
        "channel": r"(?:channel|community|channel|渠道|社区)",
        "owner": r"(?:owner|responsible|operator|负责|负责人)",
        "measurement": r"(?:metric|measure|track|observe|KPI|指标|衡量|观察)",
    },
    "follow-up-email": {
        "subject": r"(?:subject|主题|主旨)\s*[:：]",
        "next_step": r"(?:[?？]|reply|schedule|book|回复|预约)",
    },
    "sales": {
        "discovery": r"(?:discovery|qualif|need|需求|资格|访谈)",
        "activation": r"(?:activation|onboard|first value|采用|激活|上手)",
        "retention": r"(?:retention|renew|churn|expansion|续费|留存|流失|扩展)",
    },
    "experiments": {
        "primary_metric": r"(?:KPI|metric|primary outcome|指标|主指标)",
        "denominator_or_source": r"(?:denominator|source|cohort|sample|分母|来源|样本|队列)",
        "guardrail": r"(?:guardrail|safety|护栏|安全)",
        "decision_rule": r"(?:decision rule|stop|threshold|ship|revert|判定|停止|阈值|上线|回滚)",
        "time_window": r"(?:day|week|month|window|天|周|月|窗口)",
    },
}

ASSUMPTION_LABEL = r"(?:assumption|hypothesis|assume|假设|推断|未验证)"
FORMULA = r"[A-Za-z_\u4e00-\u9fff]+\s*=\s*[^\n]{2,}|\w\s*÷\s*\w"
EXTERNAL_BLOCKING = {"missing_claims"}
EVIDENCE_REVIEW = {"needs_review", "unsupported_claims", "partial", "conflict"}
KIND_CATEGORY = {
    "launch-plan": "launch",
    "sales-plan": "sales",
    "experiment-plan": "experiments",
}


def _category(kind):
    return KIND_CATEGORY.get(kind, kind)


def _checks(kind, text, audience=""):
    rules = CHECKS.get(_category(kind), {})
    found = []
    for name, pattern in rules.items():
        ok = bool(re.search(pattern, text, re.I))
        if name == "audience" and not ok and audience.strip():
            # Specific professions may have no generic audience keyword.
            phrase = re.escape(audience.strip()).removesuffix("s")
            ok = bool(phrase and re.search(r"(?<![a-z])" + phrase + r"s?(?![a-z])", text, re.I))
        found.append({"name": name, "ok": ok})
    return found


def _metrics(kind, text):
    if _category(kind) not in {"launch", "sales", "experiments"}:
        return []
    # Converting a ratio into a percentage does not establish a target.
    target_text = re.sub(r"[×*]\s*100\s*%", "", text)
    checks = []
    checks.append(
        {
            "name": "quantified_target",
            "ok": bool(
                re.search(
                    r"\b\d+(?:\.\d+)?\s*(?:%|percent|days?|weeks?|[- ]day|[- ]week|users?|teams?|天|周|用户|团队)"
                    r"|\b\d+(?:\.\d+)?\s+[A-Za-z\u4e00-\u9fff ]{2,24}\b(?:users?|teams?|customers?|用户|团队|客户)\b",
                    target_text,
                    re.I,
                )
            ),
        }
    )
    checks.append({"name": "metric_formula", "ok": bool(re.search(FORMULA, text.replace("**", "")))})
    return checks


_COUNTS = {"a": 1, "single": 1, "单行": 1, "两": 2}
_COUNTS.update(zip("一二三四五六七八九十", range(1, 11)))
_COUNTS.update(zip(("one", "two", "three", "four", "five"), range(1, 6)))


def _count(token):
    return int(token) if token.isdecimal() else _COUNTS[token.casefold()]


def _copy_checks(text, brief):
    """Only enforce explicit surface constraints. Meaning still needs review."""
    checks = [{"name": "nonempty_copy", "ok": bool(text.strip())}]
    literals = re.findall(r'(?:必须包含|必含|must include)\s*[「“"]([^」”"\n]+)[」”"]', brief, re.I)
    if literals:
        checks.append({"name": "required_literal", "ok": all(word in text for word in literals)})
    label = re.search(
        r"\b(a|one|single|two|three|four|five|\d{1,3}) (?:chinese |english )?(?:headline|title|button label)s?\b"
        r"|([一二两三四五六七八九十]|\d{1,3})[个条行句](?:(?:不同|互不相同|独立)的?)?(?:中文|英文)?(?:标题|按钮文案)|(单行)标题", brief, re.I,
    )
    if re.search(r"中文(?:标题|按钮文案)|(?:headline|title)s? in Chinese", brief, re.I):
        checks.append({"name": "chinese_copy", "ok": all(
            re.search(r"[\u3400-\u9fff]", line) for line in text.splitlines() if line.strip()
        )})
    excluded = re.search(r"(?:不能用|不得使用|禁用)([^，。；\n]+)", brief)
    if re.search(r"(?:只能用|仅限|只用)(?:中文)?汉字", brief) or (
        excluded and "汉字" in brief and all(term in excluded[1] for term in ("数字", "标点", "英文"))
    ):
        checks.append({"name": "han_only", "ok": bool(re.fullmatch(r"[\u3400-\u9fff\s]+", text))})
    buttons = label and re.search(r"按钮文案|button label", label[0], re.I)
    if buttons and not re.search(r"一行一[个条]|每行一[个条]|one per line", brief, re.I):
        label = None  # Button labels may share a line unless the brief says otherwise.
    if label and not re.search(r"\b(?:and|plus|with)\b.*(?:sentence|body|subtitle|subhead|description|cta)|副标题|正文|说明句", brief, re.I):
        count = _count(next(g for g in label.groups() if g))
        lines = [line.strip().casefold() for line in text.splitlines() if line.strip()]
        name = "button_count" if buttons else "single_headline" if count == 1 else "headline_count"
        checks.append({"name": name, "ok": len(lines) == count})
        if count > 1 and re.search(r"不同|互不相同|distinct|different", brief, re.I):
            checks.append({"name": "distinct_buttons" if buttons else "distinct_headlines", "ok": len(set(lines)) == len(lines)})
    if re.search(r"no punctuation|without punctuation|不加标点|无标点|不要标点|不带标点", brief, re.I):
        checks.append({"name": "no_punctuation", "ok": not re.search(r"[^\w\s]|_", text)})
    return checks


def _length_checks(text, brief, *, copy):
    """Apply a whole-draft cap only when the brief gives one."""
    unit = r"(?:characters?|words?|个?(?:英文单词|英文词|单词|词|汉?字))"
    size = r"(?:\d{1,5}|[一二两三四五六七八九十])"
    match = re.search(
        rf"(恰好|正好|刚好|exactly|under|less than|at most|max(?:imum)?|no more than|最多|不超过|至多|限)"
        rf"\s*({size})\s*({unit})"
        rf"|(?<![一二两三四五六七八九十\d])({size})\s*({unit})\s*(?:以?内|or fewer)", brief, re.I,
    )
    if not match:
        return []
    each = re.search(r"每[条行个句]|each|per (?:line|title|headline)", brief, re.I)
    if not copy and not re.search(r"\bin total\b|总计|合计|全文", brief, re.I) and (
        each or re.search(r"\b(?:subject|headline|title|body|cta)\b|主题|标题|正文", brief, re.I)
    ):
        return []
    prefix, count, unit, postfix_count, postfix_unit = match.groups()
    prefix = (prefix or "").casefold()
    unit = (unit or postfix_unit).casefold()
    words = "word" in unit or "词" in unit
    exact = prefix in {"恰好", "正好", "刚好", "exactly"}
    limit = _count(count or postfix_count) - int(prefix in {"under", "less than"})
    parts = text.splitlines() if copy and each else [text]
    lengths = [sum(any(c.isalnum() for c in token) for token in p.split()) if words else len(p.strip()) for p in parts]
    ok = all(n == limit if exact else n <= limit for n in lengths)
    if exact and "汉字" in unit:
        ok = ok and all(re.fullmatch(r"[\u3400-\u9fff]+", p.strip()) for p in parts)
    return [{"name": "word_limit" if words else "character_limit", "ok": ok}]


def _item(kind, text, item, *, rubric=None, brief="", audience=""):
    checks = _copy_checks(text, brief) if rubric == "copy" else (
        _checks(rubric or kind, text, audience) + _metrics(rubric or kind, text)
    )
    if rubric == "follow-up-email" and body_only(brief):
        for check in checks:
            if check["name"] == "subject":
                check.update(name="body_only", ok=not check["ok"])
    length_checks = _length_checks(text, brief, copy=rubric == "copy") if rubric else []
    checks.extend(length_checks)
    assumptions = item.get("assumptions") or []
    if not rubric:
        checks.append({
            "name": "assumptions_separated",
            "ok": bool(assumptions) or bool(re.search(ASSUMPTION_LABEL, text, re.I)),
        })
    audit = item.get("evidence_audit") or {}
    evidence_status = audit.get("status", "not_applicable")
    checks.append(
        {
            "name": "evidence_gate",
            "ok": evidence_status not in EXTERNAL_BLOCKING,
        }
    )
    passed = sum(check["ok"] for check in checks)
    score = round(100 * passed / len(checks)) if checks else 100
    status = (
        "fail"
        if score < 60 or evidence_status in EXTERNAL_BLOCKING
        or (rubric == "copy" and passed < len(checks))
        or any(not c["ok"] and c["name"] in {"body_only", "word_limit", "character_limit"} for c in checks)
        else "warn"
        if score < 85 or evidence_status in EVIDENCE_REVIEW
        else "pass"
    )
    return {
        "kind": kind,
        "score": score,
        "status": status,
        "checks": checks,
        "evidence_status": evidence_status,
        "assumptions": len(assumptions),
        "evidence_gaps": list(item.get("evidence_gaps") or []),
    }


def _tokens(text):
    return {word.casefold() for word in re.findall(r"[A-Za-z\u4e00-\u9fff]{4,}", text)}


# These are review flags, not a general test of factual support. The price
# record authenticates a rate, not a free period, rebate or refund promise.
_PROMISE = re.compile(
    r"\b(?:(?<!-)free(?! (?:up|time|of errors)\b)|discounts?|refunds?|cashback|complimentary|money.back)\b"
    r"|\b(?:waiv(?:e[ds]?|ing)|(?:fee|charge) waivers?|(?:no|zero)[ -](?:cost|charge)"
    r"(?! (?:estimate|data|breakdown)\b)|(?:is|are|month|week|year|cycle|invoice) on (?!(?-i:US) [a-z])us)\b"
    r"|零元|免(?:订阅|服务|月|年)费|终身(?:可用|使用)|免费|赠送|买\S{1,5}送|折扣|退款|返现|免单|免收|减免|不收费|(?:我们|我方|平台)买单", re.I,
)
_AUTOMATION = re.compile(r"\bautomat(?:ed|ically|es?|ion)\b|自动|一键", re.I)


def _needs_review(text, pattern, approved=()):
    # Permission for one capability does not cover a different promised action.
    allowed = {cap.strip().casefold() for cap in approved}
    for clause in re.split(r"[.!?。！？,，\n;；]|\b(?:but|and)\b", text, flags=re.I):
        if clause.strip().casefold() in allowed:
            continue
        for hit in pattern.finditer(clause):
            if not re.search(r"(?:\bno|\bwithout|\bnot|n['’]t|不提供|不支持|没有|不含|无|不予|不)\s*$",
                             clause[:hit.start()], re.I):
                return True
    return False


def _commercial_terms(text):
    # Scope a prohibition to a list of terms, never to a later affirmative offer.
    text = re.sub(r"[*_`]", "", text)
    for sentence in re.split(r"[.!?。！？\n;；]|\b(?:but|however|yet)\b|但是?|不过", text, flags=re.I):
        hit = _PROMISE.search(sentence)
        if not hit:
            continue
        prefix = sentence[:hit.start()].strip()
        if (re.fullmatch(r"no|不提供|不得承诺", prefix, re.I)
                or re.fullmatch(r"do not (?:imply|promise|offer)(?: .+,)?", prefix, re.I)):
            terms = re.split(r"\s*(?:[,、，]|\b(?:or|and)\b|或|和)\s*", sentence[hit.start():], flags=re.I)
            if all(re.fullmatch(r"(?:free trials?|discounts?|refunds?|guaranteed savings)"
                                r"(?: (?:is|are) approved)?|免费试用|折扣|退款", t.strip(), re.I)
                   for t in terms):
                continue
        if _needs_review(sentence, _PROMISE):
            return True
    return False


def _consistency(state, items):
    values = state["context"]["values"]
    texts = {item["kind"]: item.get("text", "") for item in items}
    findings = []
    audience = _tokens(values.get("audience", ""))
    content = state.get("draft_focus", {}).get("content")
    if audience:
        for kind in ("positioning", "launch-plan", "sales-plan", "experiment-plan"):
            if kind not in texts or (kind == "positioning" and content == "copy"):
                continue
            shared = audience & _tokens(texts[kind])
            # Chinese prose does not generally separate an audience phrase with spaces.
            shared.update(t for t in audience if re.search(r"[\u4e00-\u9fff]", t) and t in texts[kind].casefold())
            findings.append(
                {
                    "check": f"audience_reused_in_{kind}",
                    "ok": bool(shared),
                    "detail": ", ".join(sorted(shared))[:200] or "no shared audience term",
                }
            )
    email = state.get("draft_focus", {}).get("sales") == "follow-up-email"
    price = values.get("price")
    if price:
        amount = format_money(price["amount_minor"], price["currency"])
        for kind, text in texts.items():
            if kind not in {"pricing", "positioning", "sales-plan", "experiment-plan"}:
                continue
            if kind != "pricing" and not (
                (kind == "positioning" and content) or (kind == "sales-plan" and email)
            ):
                # Multi-purpose plans also mention budgets and competitor prices.
                # Check explicit product price lines, not unrelated USD amounts.
                text = "\n".join(
                    line for line in text.splitlines()
                    if re.search(r"\bour (?:price|pricing|subscription)\b|本产品(?:价格|定价|订阅)", line, re.I)
                )
            match = price_match(text, price)
            if match is not None or kind == "pricing":
                findings.append({
                    "check": f"price_consistent_in_{kind}",
                    "ok": match is True,
                    "detail": " ".join(filter(None, (amount, price.get("unit")))),
                })
    budget = values.get("budget")
    if budget:
        amount = format_money(budget["amount_minor"], budget["currency"])
        for kind in ("launch-plan", "sales-plan", "experiment-plan"):
            if kind in texts:
                if kind == "sales-plan" and email:
                    continue
                match = budget_match(texts[kind], budget)
                findings.append({
                    "check": f"budget_respected_in_{kind}" if match is not None else f"budget_missing_in_{kind}",
                    "ok": match is True,
                    "detail": amount,
                })
    return findings


def assess(state):
    records = []
    decision = next(
        (item for item in state["decisions"] if item["id"] == state["active_decision_id"]),
        None,
    )
    if decision:
        records.append(
            ("strategy", decision.get("recommendation", ""), decision)
        )
    for artifact in state["artifacts"]:
        if artifact["status"] == "draft":
            records.append((artifact["kind"], artifact.get("markdown", ""), artifact))
    focus = state.get("draft_focus", {})
    rubrics = {}
    if focus.get("sales") == "follow-up-email":
        rubrics["sales-plan"] = "follow-up-email"
    if focus.get("content") in {"landing-page", "copy"}:
        rubrics["positioning"] = focus["content"]
    if focus.get("content") == "pricing-page":
        rubrics["pricing"] = "pricing"
    values = state["context"]["values"]
    brief = state.get("draft_brief", values.get("goal", ""))
    items = [
        _item(kind, text, item, rubric=rubrics.get(kind),
              brief=brief, audience=values.get("audience") or "")
        for kind, text, item in records
    ]
    for item, (kind, text, _) in zip(items, records):
        item["text"] = text
    consistency = _consistency(state, items)
    failures = {c["check"] for c in consistency if not c["ok"]}
    for item in items:
        text = item.pop("text")
        issues = []
        if item["kind"] in rubrics:
            rubric = rubrics[item["kind"]]
            if (omit_price(rubric, brief) or omit_price(rubric, values.get("goal", ""))) and MONEY_PATTERN.search(text):
                issues.append("omit_price")
            if _needs_review(text, _AUTOMATION, values.get("capabilities", [])):
                issues.append("capability_review")
        # Internal experiment plans may discuss refund metrics without offering a refund.
        if item["kind"] in rubrics or item["kind"] in {"pricing", "positioning"}:
            if _commercial_terms(text):
                issues.append("commercial_terms")
        if f"price_consistent_in_{item['kind']}" in failures:
            issues.append("price_and_unit")
        if f"budget_respected_in_{item['kind']}" in failures:
            issues.append("budget_limit")
        if issues:
            item["checks"].extend({"name": name, "ok": False} for name in issues)
            item["score"] = round(100 * sum(c["ok"] for c in item["checks"]) / len(item["checks"]))
            item["status"] = "fail"
    statuses = Counter(item["status"] for item in items)
    overall = (
        "fail"
        if statuses["fail"]
        else "warn"
        if statuses["warn"] or any(not finding["ok"] for finding in consistency)
        else "pass"
    )
    return {
        "status": overall,
        "score": round(sum(item["score"] for item in items) / len(items)) if items else 0,
        "items": items,
        "consistency": consistency,
        "counts": dict(statuses),
    }


def markdown_lines(quality, *, format_text):
    lines = [
        "## Quality scorecard",
        "",
        f"Overall `{quality['status']}` · score {quality['score']}/100. "
        "Deterministic structural checks only; they do not grade factual truth or business results.",
        "",
    ]
    for item in quality["items"]:
        missing = [check["name"] for check in item["checks"] if not check["ok"]]
        lines.append(
            f"- `{item['kind']}` · {item['status']} · {item['score']}/100 · "
            f"evidence `{item['evidence_status']}` · missing {', '.join(missing) or 'none'}"
        )
        for gap in item["evidence_gaps"]:
            lines.append(f"  - gap · {format_text(gap)}")
    if quality["consistency"]:
        lines.append("")
        for finding in quality["consistency"]:
            label = "ok" if finding["ok"] else "check"
            lines.append(f"- {label} · {finding['check']} · {format_text(finding['detail'])}")
    return lines

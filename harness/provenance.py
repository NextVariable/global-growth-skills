"""Classify figures in a draft by provenance.

Only operator-supplied context and operator-authenticated decision revisions
create ``operator_input`` facts. Draft prose cannot promote its own figures to
operator input, and a mapped source cannot turn an internal constraint into an
external fact. External market assertions still need a claim and a source.
"""

from decimal import Decimal, InvalidOperation
import re

# ISO 4217 minor-unit precision for money spellings recognized below.
# Unknown codes stay in minor units and are not eligible for numeric exemption.
MINOR_DIGITS = dict.fromkeys(("USD", "EUR", "GBP", "CNY", "CAD", "AUD", "CHF"), 2)
MINOR_DIGITS.update(dict.fromkeys(("JPY", "KRW", "VND", "CLP"), 0))
MINOR_DIGITS.update(dict.fromkeys(("KWD", "BHD", "JOD", "OMR", "TND", "IQD", "LYD"), 3))
AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
CODES = "|".join(MINOR_DIGITS) + r"|RMB|dollars?|euros?|pounds?|yuan|yen|美元|欧元|日元|人民币|英镑"
MONEY_PATTERN = re.compile(
    rf"(?P<symbol>[$€£¥])\s*(?P<symbol_amount>{AMOUNT})(?P<suffix>[kKmMbB])?(?!\d|[.,]\d)"
    rf"|\b(?P<prefix>{'|'.join(MINOR_DIGITS)})\s*(?P<prefix_amount>{AMOUNT})(?!\d|[.,]\d)"
    rf"|(?<![\d.,])(?P<code_amount>{AMOUNT})\s*(?P<code>{CODES})(?![a-z])",
    re.IGNORECASE,
)
PERCENT_PATTERN = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*[%％]")
SYMBOL_CURRENCY = {"$": {"USD"}, "€": {"EUR"}, "£": {"GBP"}, "¥": {"CNY", "JPY"}}
CURRENCY_ALIASES = {
    "rmb": "CNY", "dollar": "USD", "dollars": "USD", "euro": "EUR", "euros": "EUR",
    "pound": "GBP", "pounds": "GBP", "yuan": "CNY", "yen": "JPY",
    "美元": "USD", "欧元": "EUR", "日元": "JPY", "人民币": "CNY", "英镑": "GBP",
}
EXTERNAL_SUBJECT = re.compile(
    r"\b(?:competitors?|rivals?|vendors?|third.party|market size|TAM|paying customers?)\b"
    r"|竞品|竞争对手|供应商|第三方|市场规模|付费客户", re.I,
)
CLAUSE_BOUNDARY = re.compile(r"[\n;；。！？|]|[.!?](?=\s|$)|,(?=\s)|，|\b(?:and|but|while)\b", re.I)

SUFFIX = {"k": Decimal(1000), "m": Decimal(1000000), "b": Decimal(1000000000)}
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}
PARTICIPANT = re.compile(
    r"participant|completer|person|people|team|user|customer|用户|客户|完成者|团队|人",
    re.IGNORECASE,
)
PERCENT_UNITS = {"%", "percent", "percentage", "pct"}
APPROVED_SLOTS = (
    "target_value",
    "sample_size",
    "observation_window",
    "independence_conditions",
)


def _normalize(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def format_money(amount_minor, currency):
    digits = MINOR_DIGITS.get(currency)
    if digits is None:
        return f"{amount_minor} {currency} minor units"
    major = Decimal(amount_minor).scaleb(-digits)
    return f"{major.normalize():f} {currency}"


def _money_fact(field, value):
    amount = value.get("amount_minor")
    currency = value.get("currency")
    if type(amount) is not int or not isinstance(currency, str) or not currency.strip():
        return None
    currency = currency.strip().upper()
    label = f"{field} = {format_money(amount, currency)}"
    unit = value.get("unit")
    if isinstance(unit, str) and unit.strip():
        label += f" ({unit.strip()})"
    return {
        "kind": "money",
        "field": field,
        "amount_minor": amount,
        "currency": currency,
        "label": label,
    }


def _slot_fact(field, slot):
    if field == "observation_window":
        value = slot.get("value")
        unit = slot.get("unit")
        if type(value) is not int or unit not in {"days", "weeks"}:
            return None
        days = value * (7 if unit == "weeks" else 1)
        return {
            "kind": "window",
            "field": field,
            "days": days,
            "value": value,
            "unit": unit,
            "label": f"{field} = {value} {unit}",
        }
    if field == "independence_conditions":
        values = slot.get("values")
        if not isinstance(values, list) or not values:
            return None
        return {
            "kind": "list",
            "field": field,
            "values": [str(item) for item in values],
            "label": f"{field} = " + "; ".join(str(item) for item in values),
        }
    value = slot.get("value")
    if type(value) not in {int, float} or type(value) is bool:
        return None
    unit = slot.get("unit")
    label = f"{field} = {value}"
    if isinstance(unit, str) and unit.strip():
        label += f" {unit.strip()}"
    return {
        "kind": "number",
        "field": field,
        "value": value,
        "unit": unit,
        "label": label,
    }


def internal_facts(context=None, contract=None):
    """Return figures the operator supplied or approved, never model claims."""
    facts = []
    context = context or {}
    for field in ("budget", "price"):
        value = context.get(field)
        if isinstance(value, dict):
            fact = _money_fact(field, value)
            if fact:
                facts.append(fact)
    goal = context.get("goal")
    if isinstance(goal, str) and goal.strip():
        facts.append(
            {
                "kind": "text",
                "field": "goal",
                "label": f"goal = {_normalize(goal)[:200]}",
            }
        )
    if isinstance(contract, dict):
        budget = contract.get("budget_constraints")
        if isinstance(budget, dict) and budget.get("state") == "decided":
            fact = _money_fact("budget_constraints", budget)
            if fact:
                facts.append(fact)
        if contract.get("approval_status") == "approved":
            for field in APPROVED_SLOTS:
                slot = contract.get(field)
                if isinstance(slot, dict) and slot.get("state") == "decided":
                    fact = _slot_fact(field, slot)
                    if fact:
                        facts.append(fact)
    return facts


def _money_token(match):
    if match.group("symbol"):
        raw = match.group("symbol_amount")
        suffix = (match.group("suffix") or "").casefold()
        currencies = SYMBOL_CURRENCY[match.group("symbol")]
    else:
        raw = match.group("prefix_amount") or match.group("code_amount")
        code = match.group("prefix") or match.group("code")
        suffix = ""
        currencies = {CURRENCY_ALIASES.get(code.casefold(), code.upper())}
    try:
        amount = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None
    if suffix:
        amount *= SUFFIX[suffix]
    return amount, currencies


def _clause(text, match):
    start = 0
    for separator in CLAUSE_BOUNDARY.finditer(text, 0, match.start()):
        start = separator.end()
    following = CLAUSE_BOUNDARY.search(text, match.end())
    end = following.start() if following else len(text)
    before = text[start:match.start()].strip().casefold()
    after = text[match.end():end].strip().casefold()
    return before, after


def _money_role(text, match):
    before, after = _clause(text, match)
    if EXTERNAL_SUBJECT.search(before + " " + after):
        return None
    if (
        re.search(r"(?:试点|本轮|本项目|推广)?(?:总|现金|投放|推广)?预算\s*(?:为|是|上限为|[:：=])?\s*$", before)
        or re.search(r"(?:^|\b(?:our|the|this|approved|pilot|total|cash|trial|promotion) )"
                     r"(?:(?:our|the|this|approved|pilot|total|cash|trial|promotion|project|monthly|quarterly|weekly|yearly) ){0,4}budget\s*(?:(?:is|of|at)\b|[:=])?\s*$", before)
        or (
            re.search(r"^\s*(?:(?:cash|total|pilot|promotion)\s+)*budget\b", after)
            and re.search(r"^(?:a |the |our |approved |keep |run |with |use |set )|\b(?:pilot|budget)\b", before)
        )
        or (
            re.search(r"^\s*(?:pilot|trial)\b", after)
            and re.search(r"\b(?:run|plan|propose|design|use|our|approved)\b", before)
        )
        or re.search(r"^(?:试点|推广|现金|总)*预算", after)
    ):
        return "budget"
    # "Our price excludes a fee of $X" quotes the fee, not the product rate.
    if re.search(r"\b(?:excludes?|excluding|plus|extra|additional)\b.*\b(?:fees?|surcharges?)\b", before):
        return None
    if (
        re.search(r"^(?:[-#> ]+)?(?:开源软件许可|软件许可|本产品(?:定价|价格|订阅)|许可费用)"
                  r"[^0-9.,;]{0,20}$", before)
        or re.search(r"\bour (?:price|pricing|licen[cs]e|subscription)[^0-9.,;]{0,25}$", before)
        or re.search(r"^(?:[-#> ]+)?(?:the )?(?:open.source software |software |open.source )"
                     r"licen[cs]e[^0-9.,;]{0,25}$", before)
        or (
            re.search(r"^\s*(?:for\s+)?(?:our|this project's)\s+(?:software\s+)?licen[cs]e\b", after)
            and not re.search(r"[a-z]", before)
        )
    ):
        return "price"
    return None


def _match_money(token, facts, role):
    if token is None or role is None:
        return None
    amount, currencies = token
    fields = {"budget", "budget_constraints"} if role == "budget" else {"price"}
    candidates = [f for f in facts if f["kind"] == "money" and f["field"] in fields]
    for fact in candidates:
        currency = fact["currency"]
        if currency in currencies and currency in MINOR_DIGITS and (
            Decimal(fact["amount_minor"]) == amount.scaleb(MINOR_DIGITS[currency])
        ):
            return fact
    return None


# Price matching is conservative. A separate invoice cadence is not a rate.
_UNITS = {
    "席位": "seat", "席": "seat", "座席": "seat", "人": "person",
    "用户": "user", "团队": "team", "账户": "account", "工作室": "studio",
    "季度": "quarter", "季": "quarter", "quarterly": "quarter", "月": "month", "年": "year", "周": "week", "天": "day",
    "mo": "month", "yr": "year", "monthly": "month", "annually": "year", "yearly": "year", "weekly": "week",
}


def _units(text):
    text = text.replace("／", "/")
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\b(?:billed|invoiced|paid|charged(?: to (?:your|the) card)?)\s+(?:monthly|quarterly|annually|yearly|weekly)\b", "", text.casefold())
    text = re.sub(r"\b(monthly|quarterly|annually|yearly|weekly)\b", r"per \1", text)
    text = re.sub(r"\bfor each\b", "each", text)
    text = re.sub(r"(?:每|/)\s*(?:个|名)?(席位|座席|席|团队|工作室|用户|账户|人|季度|季|月|年|周|天)",
                  lambda m: " per " + _UNITS[m[1]] + " ", text)
    values = re.findall(r"(?:\bper\s+|\beach\s+|/\s*)([a-z][a-z0-9_-]*)", text)
    return sorted(_UNITS.get(v, v) for v in values)


def _matches_unit(line, unit):
    unit = " ".join(unit.casefold().split())
    if not unit:
        return True
    # Support custom units without equating "API call" and "API key".
    if " " in unit and " per " not in unit and not unit.startswith("per "):
        return bool(re.search(r"(?:\bper\s+|/)\s*" + re.escape(unit) + r"(?!\w)", line, re.I))
    expected = _units(unit if unit.startswith(("每", "per ")) else "per " + unit)
    return bool(expected) and _units(line) == expected


def _checked_money(text, match, currency):
    """Reject ambiguous signs, scales and currency labels before comparing amounts."""
    before, after = text[:match.start()], text[match.end():]
    if "\n" in match[0] or re.search(r"[-−]\s*$", before):
        return None
    if re.match(r"\s*(?:[kmb]|thousand|million|billion)\b|\s*[千万亿]", after, re.I):
        return None
    prefix = re.search(rf"\b({CODES})[ \t]*$", before, re.I)
    suffix = re.match(rf"[ \t]*({CODES})(?![a-z])", after, re.I)
    for label in (prefix, suffix):
        if label and CURRENCY_ALIASES.get(label[1].casefold(), label[1].upper()) != currency:
            return None
    return _money_token(match)


# Parse fees only inside the clause that names them. Unresolved charges
# require review even when the base amount alone fits.
_EXTRA_COST = re.compile(
    r"\b(?:fees?\b|surcharges?\b|extra costs?|additional (?:mandatory )?(?:spend|costs?)|"
    r"plus (?:a |an )?(?:mandatory )?[$€£¥\d])|另加|另需支付|额外(?:费用|支出)|安装费|附加费", re.I,
)


def budget_match(text, budget):
    """Check explicit caps against one basis. None means no comparable budget."""
    text = re.sub(r"[*`_]", "", text)
    currency = budget["currency"]
    digits = MINOR_DIGITS.get(currency)
    basis = (budget.get("unit") or "").casefold().strip()
    # Project labels such as "paid promotion for the pilot" describe total caps.
    expected = _units(basis)
    if " per " in basis or basis in {"day", "week", "month", "quarter", "year"}:
        expected = _units("per " + basis)
    cap = None
    extras = 0
    # A bare field name in a scope checklist adds no charge. Keep every
    # amount and all qualified, mandatory or unresolved fees in the scan.
    fee_text = re.sub(r"\b(scope|deliverables?|timing|dates?),\s+fees?,"
                      r"(?=\s+(?:and\s+)?(?:scope|deliverables?|timing|dates?)\b)",
                      r"\1,", text, flags=re.I)
    for clause in CLAUSE_BOUNDARY.split(fee_text):
        if not _EXTRA_COST.search(clause):
            continue
        if re.fullmatch(r"\s*(?:no (?:extra |additional |setup )?fees?|无额外费用)\s*", clause, re.I):
            continue
        # Quoting rules alone are not spending commitments. Always inspect
        # explicit amounts, mandatory charges and separate clauses.
        if not re.search(r"\d|[$€£¥]|\b(?:mandatory|required|extra|setup|applies|plus|tbd|payable)\b",
                         clause, re.I):
            if re.match(r"\s*(?:do not|never) (?:convert|quote|charge|promise)\b", clause, re.I):
                continue
            if re.search(r"\b(?:seat|customer|subscription|product) price\b.*"
                         r"\b(?:separate|distinct) from\b.*\bfees?\s*$", clause, re.I):
                continue
        # A base budget does not resolve an adjacent unpriced charge.
        if not any(_money_role(clause, m) != "budget" for m in MONEY_PATTERN.finditer(clause)):
            return False
    for match in MONEY_PATTERN.finditer(text):
        before, after = _clause(text, match)
        role = _money_role(text, match)
        if role == "price" or re.fullmatch(r"subscription\s*[:=]?", before):
            continue
        additive = role != "budget"
        if additive and not _EXTRA_COST.search(before + " " + match[0] + " " + after):
            # An unclassified amount must never silently reduce the sum.
            return False if cap is not None or re.search(r"\bbudget\b|预算", text, re.I) else None
        token = _checked_money(text, match, currency)
        if not token or digits is None or currency not in token[1]:
            return False
        minor = token[0].scaleb(digits)
        if minor != minor.to_integral_value() or minor > budget["amount_minor"]:
            return False
        # A comma may separate the quoted amount from its billing unit.
        suffix = re.match(r"[，,]\s*((?:每|per |each )[^，,。.;；\n]+)", text[match.end():], re.I)
        units = _units(" ".join((before, after, suffix[1] if suffix else "")))
        if units != expected:
            return False
        if additive:
            extras += minor
        elif cap is not None and cap != minor:
            return False  # Conflicting caps need review, even if both are below the limit.
        else:
            cap = minor
    return cap + extras <= budget["amount_minor"] if cap is not None else None


def price_match(text, price):
    """None means no recognized price. False requires correction or manual review."""
    text = re.sub(r"[*`_]", "", text)
    matches = list(MONEY_PATTERN.finditer(text))
    if not matches:
        return None
    expected = _money_fact("price", price)
    if not expected:
        return False
    for m in matches:
        if not _match_money(_checked_money(text, m, expected["currency"]), [expected], "price"):
            return False
    unit = price.get("unit")
    if not unit:
        return True
    # Require a complete basis for every quote, not a unit found elsewhere in the draft.
    for line in text.splitlines():
        quotes = list(MONEY_PATTERN.finditer(line))
        if not quotes:
            # A cost-estimate CTA may name the agreed period without restating the rate.
            other_units = set(_units(line))
            if other_units.difference(_units("per " + unit)):
                return False
        for i, match in enumerate(quotes):
            start = match.start() if i else 0
            end = quotes[i + 1].start() if i + 1 < len(quotes) else len(line)
            if not _matches_unit(line[start:end], unit):
                return False
    return True


def _match_percent(match, facts):
    value = Decimal(match.group("value"))
    for fact in facts:
        if fact["kind"] != "number":
            continue
        if str(fact.get("unit") or "").casefold() not in PERCENT_UNITS:
            continue
        if Decimal(str(fact["value"])) == value:
            return fact
    return None


def _number_pattern(value):
    words = [word for word, number in NUMBER_WORDS.items() if number == value]
    return r"\b(?:" + "|".join([re.escape(str(value))] + words) + r")\b"


def _window_token(fact, text):
    pattern = rf"(?<!\d)(?P<number>\d+|{'|'.join(NUMBER_WORDS)})[\s-]*(?P<unit>days?|weeks?|周|天)"
    for match in re.finditer(pattern, text, re.IGNORECASE):
        number = match.group("number").casefold()
        duration = int(number) if number.isdecimal() else NUMBER_WORDS[number]
        if match.group("unit").casefold() in {"week", "weeks", "周"}:
            duration *= 7
        if duration == fact["days"] and not EXTERNAL_SUBJECT.search(" ".join(_clause(text, match))):
            return _normalize(match.group(0))
    return None


def _number_token(fact, text):
    value = fact["value"]
    if type(value) is not int:
        return None
    pattern = _number_pattern(value)
    for match in re.finditer(pattern, text, re.IGNORECASE):
        nearby = text[max(0, match.start() - 40) : match.end() + 40]
        if PARTICIPANT.search(nearby) and not EXTERNAL_SUBJECT.search(" ".join(_clause(text, match))):
            return _normalize(match.group(0))
    return None


def _own_price_card(text, context):
    """Recognize a standalone own-price line only in a scoped single-product card."""
    product, price = context.get("product"), context.get("price")
    if not product or not price or EXTERNAL_SUBJECT.search(text):
        return False
    lines = text.strip().splitlines()
    if not lines or not re.fullmatch(r"#{1,2}\s+" + re.escape(product) + r"(?: pricing| 定价)?", lines[0], re.I):
        return False
    if any(line.startswith("#") or line.rstrip().endswith((":", "：")) for line in lines[1:]):
        return False
    matches = list(MONEY_PATTERN.finditer(text))
    if len(matches) != 1 or not price.get("unit"):
        return False
    line = next((line.strip() for line in lines if MONEY_PATTERN.search(line)), "")
    match = MONEY_PATTERN.match(line)
    if not match or not price_match(line, price):
        return False
    # Only canonical rate lines qualify. Other statements need explicit attribution.
    basis = re.escape(price["unit"].strip())
    currency = re.escape(price["currency"])
    return bool(re.fullmatch(rf"(?:\s+{currency})?\s+per\s+{basis}\.?", line[match.end():], re.I))


def classify(text, flags, facts, *, price_card=None):
    """Split prose flags into explained operator inputs and external facts."""
    text = re.sub(r"[*`_]", "", text or "")
    operator = []
    external = []
    external_flags = set()
    seen = set()

    def explain(fact, token, flag):
        key = (fact["field"], _normalize(token).casefold())
        if key in seen:
            return
        seen.add(key)
        operator.append(
            {
                "category": "operator_input",
                "label": f'{fact["label"]} · matched "{_normalize(token)[:120]}"',
                "field": fact["field"],
                "flag": flag,
            }
        )

    for flag in flags:
        if flag == "price_in_prose":
            found = list(MONEY_PATTERN.finditer(text))
            if not found:
                external_flags.add(flag)
                continue
            own_card = price_card and _own_price_card(text, price_card)
            for match in found:
                token = _money_token(match)
                fact = _match_money(token, facts, "price" if own_card else _money_role(text, match))
                if fact and _checked_money(text, match, fact["currency"]):
                    explain(fact, match.group(0), flag)
                else:
                    token_text = _normalize(match.group(0))
                    external.append(
                        {
                            "category": "external_evidence",
                            "label": f'unmatched amount "{token_text[:120]}"',
                            "flag": flag,
                        }
                    )
                    external_flags.add(flag)
        elif flag == "percentage_claim_in_prose":
            found = list(PERCENT_PATTERN.finditer(text))
            if not found:
                external_flags.add(flag)
                continue
            for match in found:
                before, after = _clause(text, match)
                fact = None
                if not EXTERNAL_SUBJECT.search(before + " " + after) and re.search(
                    r"^(?:(?:our|the) )?approved\s+(?:[a-z-]+\s+){0,3}(?:target|threshold|gate)(?: is| of|:)?\s*$|^已批准.{0,20}(?:门槛|目标)(?:为|是|：)?\s*$",
                    before,
                ):
                    fact = _match_percent(match, facts)
                if fact:
                    explain(fact, match.group(0), flag)
                else:
                    token_text = _normalize(match.group(0))
                    external.append(
                        {
                            "category": "external_evidence",
                            "label": f'unmatched percentage "{token_text[:120]}"',
                            "flag": flag,
                        }
                    )
                    external_flags.add(flag)
        else:
            external_flags.add(flag)

    for fact in facts:
        if fact["kind"] == "window":
            token = _window_token(fact, text)
            if token:
                explain(fact, token, "observation_window")
        elif fact["kind"] == "number" and fact.get("field") in {
            "target_value",
            "sample_size",
        }:
            token = _number_token(fact, text)
            if token:
                explain(fact, token, fact["field"])
    return {
        "operator_input": operator,
        "external": external,
        "external_flags": sorted(external_flags),
    }

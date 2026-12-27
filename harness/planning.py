"""Select a subset of roles and bind edges only between selected stages."""

import re

from .contracts import HarnessError
from .registry import ROLES

DEFAULT = ("strategy", "content")
PARENTS = {
    "strategy": (),
    "content": ("strategy",),
    "launch": ("content", "strategy"),
    "sales": ("strategy", "content"),
    "experiments": ("strategy", "content", "launch", "sales"),
}
HANDOFF_KINDS = {
    "launch": ("positioning", "capabilities"),
    "sales": ("positioning", "pricing", "capabilities"),
    "experiments": ("positioning", "launch-plan", "sales-plan"),
}
OUTPUTS = {
    "launch": "launch-plan",
    "sales": "sales-plan",
    "experiments": "experiment-plan",
}
# --goal accepts bounded shortcuts. Hosts should use --stages for open-ended requests.
FULL_GOALS = {"full workflow", "full gtm", "完整 gtm", "完整gtm", "全链路", "全链路 gtm", "全链路gtm"}
# A short label can select one deliverable inside a stage.
FOCUS_LABELS = {
    "landing-page": ("landing copy", "landing page", "landing page copy", "落地页", "落地页文案"),
    "pricing-page": ("pricing page", "pricing page copy", "定价页", "定价页文案"),
    "copy": ("copy", "文案", "headline", "标题"),
    "follow-up-email": (
        "销售跟进邮件", "跟进邮件", "销售跟进邮件草稿", "follow-up email", "follow up email",
        "sales follow-up email", "sales follow up email",
    ),
}
FOCUS_BY_LABEL = {label: focus for focus, labels in FOCUS_LABELS.items() for label in labels}
FOCUS_KIND = {"landing-page": "positioning", "pricing-page": "pricing", "copy": "positioning"}
ALIASES = {
    "strategy": ("strategy", "market", "market strategy", "战略", "市场", "市场研究", "市场战略"),
    "content": ("content", "内容"),
    "launch": (
        "launch", "acquisition", "channel", "channel acquisition",
        "获客", "渠道", "发布", "渠道获客", "渠道发布",
    ),
    "sales": ("sales", "retention", "销售", "销售跟进", "留存", "续费"),
    "experiments": ("experiment", "experiments", "实验", "增长实验", "复盘"),
}
STAGES_BY_LABEL = {name: (stage,) for stage, names in ALIASES.items() for name in names}
# Existing compound shortcut for retention work plus experiment design.
STAGES_BY_LABEL["retention experiment"] = ("sales", "experiments")
for label, focus in FOCUS_BY_LABEL.items():
    STAGES_BY_LABEL[label] = ("sales",) if focus == "follow-up-email" else ("content",)
GOAL_ERROR = "Unclear goal. Use --stages followed by one or more of: " + ", ".join(ROLES)


def omit_price(focus, brief):
    """Only unambiguous exclusions remove a draft's price dependency."""
    return focus in {"copy", "landing-page", "follow-up-email"} and bool(re.search(
        r"\b(?:no|omit|without(?: any mention of)?|do not (?:include|mention|quote)) "
        r"(?:(?:a|the|any) )?pric(?:e|es|ing)\b(?=\s*(?:$|[,.!?;:]|\b(?:and|or|in|on|for)\b))"
        r"|不(?:要)?报价(?=$|[\s，。；、,;.!！])"
        r"|不(?:要)?(?:提及?|含|带|写|展示|标注)(?:任何)?(?:价格|报价|定价|费用)(?!变动|变化|调整|上调|涨幅)",
        brief, re.I,
    ))


def body_only(brief):
    return bool(re.search(r"只(?:写|要|给|输出)(?:英文|中文)?(?:邮件)?正文|不要主题|\bbody only\b", brief, re.I))


def _goal_scope(goal):
    text = " ".join(goal.casefold().split()).strip("。.!！")
    if text in FULL_GOALS:
        return list(ROLES), {}

    requested, excluded = {}, {}
    for clause in re.split(r"\s*[,，;；]\s*", text):
        negative = re.match(r"^(?:不要做|不要写|不做|不写|不要|no |not )", clause)
        if negative:
            clause = clause[negative.end():].strip()
            if clause in FULL_GOALS:
                continue  # "not the full workflow" never adds a stage
        else:
            clause = re.sub(
                r"^(?:只想做|只做|只要|只写|优化|only )?(?:一份|一封|一页)?(?:完整的?)?", "", clause
            )
            clause = clause.removesuffix(" only").removesuffix("计划").strip()

        for item in re.split(r"\s+and\s+|和|与|、", clause):
            label = item.strip()
            stages = STAGES_BY_LABEL.get(label)
            if not stages:
                raise HarnessError(GOAL_ERROR)
            selection = excluded if negative else requested
            for stage in stages:
                selection.setdefault(stage, set()).add(FOCUS_BY_LABEL.get(label))

    # Keep stage-wide exclusions separate from the names of individual drafts.
    if not requested or requested.keys() == ROLES.keys():
        raise HarnessError(GOAL_ERROR)
    focuses = {}
    for stage, choices in requested.items():
        blocked = excluded.get(stage, set())
        if len(choices) != 1:
            raise HarnessError("Use a separate --goal for each draft or --stages for the full stage.")
        focus = next(iter(choices))
        if blocked and (None in blocked or focus is None or focus in blocked):
            raise HarnessError(GOAL_ERROR)
        if focus:
            focuses[stage] = focus
    return requested, focuses


def run_plan(stages=None, goal=None):
    """Preserve legacy lists. For named drafts store only canonical IDs, never raw prompts."""
    focuses = {}
    if stages is None:
        stages, focuses = (DEFAULT, {}) if goal is None else _goal_scope(goal)
    if not stages or len(set(stages)) != len(stages) or set(stages) - ROLES.keys():
        raise HarnessError("select unique, known stages")
    ordered = [stage for stage in ROLES if stage in stages]
    return {stage: focuses.get(stage) for stage in ordered} if focuses else ordered


def plan(stages=None, goal=None):
    """Expose the ordered stage IDs for callers that only need routing."""
    return list(run_plan(stages, goal))

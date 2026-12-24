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
ALIASES = {
    "strategy": ("strategy", "market", "market strategy", "战略", "市场", "市场研究", "市场战略"),
    "content": (
        "content", "copy", "landing copy", "landing page", "landing page copy",
        "内容", "文案", "落地页", "落地页文案", "定价页文案",
    ),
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
GOAL_ERROR = "Unclear goal. Use --stages followed by one or more of: " + ", ".join(ROLES)


def _goal_stages(goal):
    text = " ".join(goal.casefold().split()).strip("。.!！")
    if text in FULL_GOALS:
        return list(ROLES)

    requested, excluded = set(), set()
    for clause in re.split(r"\s*[,，;；]\s*", text):
        negative = re.match(r"^(?:不要做|不做|不要|no |not )", clause)
        if negative:
            clause = clause[negative.end():].strip()
            if clause in FULL_GOALS:
                continue  # "not the full workflow" never adds a stage
        else:
            clause = re.sub(
                r"^(?:只想做|只做|只要|只写|优化|only )?(?:一份)?(?:完整的?)?", "", clause
            )
            clause = clause.removesuffix(" only").removesuffix("计划").strip()

        for item in re.split(r"\s+and\s+|和|与|、", clause):
            stages = STAGES_BY_LABEL.get(item.strip())
            if not stages:
                raise HarnessError(GOAL_ERROR)
            (excluded if negative else requested).update(stages)

    # All five stages require a full-workflow label or explicit --stages.
    if not requested or requested & excluded or requested == set(ROLES):
        raise HarnessError(GOAL_ERROR)
    return requested


def plan(stages=None, goal=None):
    if stages is None:
        stages = DEFAULT if goal is None else _goal_stages(goal)
    if not stages or len(set(stages)) != len(stages) or set(stages) - ROLES.keys():
        raise HarnessError("select unique, known stages")
    return list(stage for stage in ROLES if stage in stages)

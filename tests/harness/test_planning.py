"""Short CLI goals are shortcuts. Free-form instructions belong to the host."""

import unittest

from harness.contracts import HarnessError
from harness.planning import plan

ALL = ["strategy", "content", "launch", "sales", "experiments"]

# Preserve both positive controls and observed failures from the initial audit.
AUDIT = [
    ("完整 GTM", ALL),
    ("优化渠道获客", ["launch"]),
    ("只写文案", ["content"]),
    ("只做销售跟进", ["sales"]),
    ("只做市场研究", ["strategy"]),
    ("只做实验", ["experiments"]),
    ("只要一份完整的渠道发布计划", ["launch"]),
    ("只做一份完整的销售跟进计划", ["sales"]),
    ("只写落地页", ["content"]),
    ("不做全链路，只想做实验", ["experiments"]),
    ("不要做销售，只做实验", ["experiments"]),
    ("只做定价页文案，不做渠道", ["content"]),
]


class PlanningTests(unittest.TestCase):
    def test_audit(self):
        for goal, expected in AUDIT:
            with self.subTest(goal=goal):
                self.assertEqual(plan(goal=goal), expected)

    def test_shortcuts_and_scope(self):
        for goal, expected in [
            (" Full   workflow ", ALL),
            ("全链路", ALL),
            ("完整GTM", ALL),
            ("launch and content", ["content", "launch"]),
            ("市场研究和渠道获客", ["strategy", "launch"]),
            ("sales, not content", ["sales"]),
            ("retention experiment", ["sales", "experiments"]),
            ("landing page only", ["content"]),
            ("experiments only, no sales", ["experiments"]),
            ("只做获客，不做全链路", ["launch"]),
            ("不做销售，只做渠道和实验", ["launch", "experiments"]),
        ]:
            with self.subTest(goal=goal):
                self.assertEqual(plan(goal=goal), expected)

    def test_ambiguous_scope_requires_explicit_stages(self):
        for goal in (
            "", "  ", "完整", "不做全链路", "不要做销售", "销售，不做销售",
            "全链路，不做实验", "完整 GTM 或只做文案", "不做市场也不做文案",
            "只写销售文案", "不要做销售和实验", "not a full workflow",
            "marketplace", "copyright", "wholesale", "full workflow except sales",
            "content or launch", "launch and mystery", "sales without retention",
            "retention experiment, no sales",
        ):
            with self.subTest(goal=goal), self.assertRaisesRegex(HarnessError, "--stages"):
                plan(goal=goal)

    def test_host_and_legacy_entry_points(self):
        self.assertEqual(plan(), ["strategy", "content"])
        self.assertEqual(plan(stages=["sales", "strategy"]), ["strategy", "sales"])
        for stages in ([], ["unknown"], ["launch", "launch"]):
            with self.subTest(stages=stages), self.assertRaises(HarnessError):
                plan(stages=stages)

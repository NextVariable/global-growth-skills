import importlib.util
import json
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def load_module():
    spec = importlib.util.spec_from_file_location(
        "evaluate_rc3", ROOT / "scripts" / "evaluate_rc3.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvaluateRc3Tests(unittest.TestCase):
    def test_deterministic_modes_separate_evidence_classes(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "rc3.json"
            self.assertEqual(module.main(["--mode", "all", "--report", str(report)]), 0)
            data = json.loads(report.read_text(encoding="utf-8"))

        self.assertEqual(data["modes"], ["fixture", "reference"])
        self.assertEqual(len(data["cases"]), 8)
        for row in data["cases"]:
            self.assertEqual(row["stages"], ["strategy", "content", "launch", "sales", "experiments"])
            self.assertEqual(row["completion"], 1.0)
        self.assertTrue(all(item["evidence_class"] == "deterministic_fixture" for item in data["cases"]))
        self.assertTrue(all(item["business_outcome"] == "not_measured" for item in data["cases"]))
        self.assertEqual(data["summary"]["error_cases"], 0)
        self.assertEqual(data["summary"]["stage_failures"], 0)
        self.assertEqual(data["summary"]["real_model_execution"], {"status": "not_run", "calls": 0})
        self.assertEqual(data["summary"]["cost"]["status"], "not_incurred")
        self.assertLess(
            data["summary"]["quality_by_mode"]["fixture"],
            data["summary"]["quality_by_mode"]["reference"],
        )

    def test_errors_produce_a_report_and_a_failing_exit_code(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp, patch.object(module, "run_case", side_effect=RuntimeError("broken")):
            report = Path(tmp) / "error.json"
            self.assertNotEqual(module.main(["--report", str(report)]), 0)
            self.assertEqual(json.loads(report.read_text())["summary"]["error_cases"], 4)

    def test_shortened_plan_cannot_claim_success(self):
        module = load_module()
        result = {"failures": [], "stages": ["strategy", "content"], "status": "completed",
                  "completion": 1, "quality": {"score": 100}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(module, "run_case", return_value=result):
            self.assertNotEqual(module.main(["--report", str(Path(tmp) / "short.json")]), 0)

    def test_reference_converts_minor_units_for_each_currency(self):
        adapter = load_module().ReferenceAdapter()
        for minor, code, expected in [(200000, "USD", "2000 USD"), (8000, "JPY", "8000 JPY"),
                                      (1100, "KWD", "1.1 KWD")]:
            money = dict(amount_minor=minor, currency=code, unit="team")
            for stage, kind in (("strategy", None), ("content", "pricing"), ("launch", "launch-plan"),
                                ("sales", "sales-plan"), ("experiments", "experiment-plan")):
                result = adapter.execute({"stage": stage, "artifact_kind": kind,
                                          "context": {"budget": money, "price": money}})
                self.assertIn(expected, result.get("recommendation") or result["markdown"])

    def test_model_mode_requires_model_name(self):
        module = load_module()
        with self.assertRaises(SystemExit):
            module.main(["--mode", "model", "--report", "/tmp/unused.json"])


if __name__ == "__main__":
    unittest.main()

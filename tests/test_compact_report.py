import json
import pathlib
import tempfile
import unittest

from testlib import load_script_module
from test_render_report import callgrind_results


report = load_script_module("compact_report", "scripts/compact_report.py")
renderer = load_script_module("render_report", "scripts/render_report.py")


class CompactReportTests(unittest.TestCase):
    def setUp(self):
        self.results = callgrind_results()
        markdown, summary = renderer.render_markdown(self.results, 3, "gungraun", 1, "abc", None,
            [], 10, "gungraun-history", None, None, None, False)
        self.lane = {"summary-gungraun.json": summary, "report-gungraun.md": markdown}
        self.context = {
            "run": {"head_sha": "abc", "html_url": "https://example.com/run", "conclusion": "success"},
            "jobs": [{"name": "Benchmarks (postgres) / precompile (01ab-base, default)", "status": "completed",
                      "started_at": "2026-01-01T00:00:00Z", "completed_at": "2026-01-01T00:02:00Z",
                      "html_url": "https://example.com/job"}],
            "lanes": [self.lane], "results": self.results,
            "expected": [["gungraun", item["benchmark_name"]] for item in self.results],
        }

    def test_native_and_archived_verdicts_match(self):
        current = report.final_comment(self.context)
        summary = self.lane["summary-gungraun.json"]
        del summary["comparisons"], summary["threshold_pct"]
        self.assertEqual(report.final_comment(self.context), current)
        visible = current["comment"].split("<details>")[0]
        self.assertIn("## Performance · 1 unaccepted regression", visible)
        self.assertIn("Unaccepted regressions · fast_path (+10.00%)", visible)
        self.assertNotIn("alt_path", visible)
        self.assertIn("Slowest job **2 min** (Postgres precompile, base)", current["comment"])
        self.assertFalse(current["problems"])

    def test_empty_selection_is_distinct_from_missing_or_partial_evidence(self):
        for expected, rows, heading in [([], [], "No benchmarks selected"), (None, [], "Results incomplete"),
                (self.context["expected"], [], "Results incomplete"), (self.context["expected"], self.results[:1], "Results incomplete")]:
            with self.subTest(expected=expected, rows=len(rows)):
                context = {**self.context, "expected": expected, "lanes": [], "results": rows}
                body = report.final_comment(context)["comment"]
                self.assertEqual(body.splitlines()[0], "## Performance · " + heading)
                if not rows:
                    self.assertNotIn("| Benchmark", body)

    def test_root_action_and_workflow_link_evidence_and_keep_history(self):
        selection = {"cases": self.results}
        context = {"run_url": "https://example.com/run", "evidence_url": "https://example.com/archive", "jobs": []}
        with tempfile.TemporaryDirectory() as temp:
            directory = pathlib.Path(temp)
            (directory / "summary-gungraun.json").write_text(json.dumps(self.lane["summary-gungraun.json"]))
            plan = directory / "selection.json"
            plan.write_text(json.dumps(selection))
            body = report.action_comment(directory, context)
            self.assertEqual(report.action_comment(directory, {**context, "selection_path": str(plan)}), body)
            self.assertIn("[Complete evidence](https://example.com/archive)", body)
            self.assertIn("<!-- gungraun-history:", body)
            selection["cases"].append({**self.results[0], "feature_name": "unmeasured"})
            plan.write_text(json.dumps(selection))
            self.assertIn("Results incomplete", report.action_comment(directory, {**context, "selection_path": str(plan)}))

    def test_clean_run_shows_largest_movements_and_keeps_rows_collapsed(self):
        markdown, summary = renderer.render_markdown(self.results, 50, "gungraun", 1, "abc", None,
            [], 10, "gungraun-history", None, None, None, False)
        self.lane.update({"summary-gungraun.json": summary, "report-gungraun.md": markdown})
        visible = report.final_comment(self.context)["comment"].split("<details>")[0]
        self.assertEqual(visible, """## Performance · 0 regressions above threshold

2 benchmarks measured · 1 improved · `abc`

| Backend | Measured | Improved | Unaccepted | Accepted | Threshold |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gungraun | 2 | 1 | 0 | 0 | 50% |

Largest slowdown fast_path **+10.00%** · Largest improvement alt_path **-10.00%**

""")

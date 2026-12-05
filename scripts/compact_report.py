"""Render a compact PR comment from one or more Rust PR Bench lanes."""

import html
import json
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


def seconds(start, end):
    if not start or not end:
        return 0
    return max(0, (datetime.fromisoformat(end.replace("Z", "+00:00"))
                   - datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds())


def escape(value):
    return html.escape(str(value)).replace("|", "&#124;").replace("\n", " ")


def label(value):
    # Artifact strings appear inline in the PR. Keep long names and Markdown
    # syntax literal; the downloadable evidence preserves the original values.
    plain = " ".join(str(value).split())
    return escape(plain if len(plain) <= 180 else plain[:179] + "…").translate(
        {ord(char): f"&#{ord(char)};" for char in "\\[]`*@~"})


@dataclass
class BackendReport:
    backend: str
    counts: dict
    threshold: float
    statuses: dict


def lane_results(files, head_sha):
    """Use the pinned action's verdict, including its approved exceptions."""
    results = []
    for backend in ("gungraun", "criterion"):
        summary = files.get(f"summary-{backend}.json", {})
        if not summary.get("count"):
            continue
        latest = summary["latest"]
        if latest["commit"] != head_sha:
            raise ValueError("Benchmark summary belongs to another revision")
        counts = {key: int(latest["summary"][key]) for key in ("improved", "regressions", "accepted_regressions")}
        if "comparisons" in summary:
            statuses = {(backend, row["benchmark_name"], row["feature_name"]): row["status"]
                        for row in summary["comparisons"]}
            if len(statuses) != summary["count"]:
                raise ValueError(f"Incomplete {backend} comparison data")
            results.append(BackendReport(backend, counts, summary["threshold_pct"], statuses))
            continue
        # v1.4.1 publishes the threshold and individual verdicts in Markdown.
        # Only read its named benchmark tables, never the per-metric verdicts.
        markdown = files[f"report-{backend}.md"]
        threshold = re.search(r"^Regression threshold: \*\*([\d.]+)%\*\*$", markdown, re.M)
        statuses = {}
        for feature, table in re.findall(
                r"<details><summary><strong>([^\n]+)</strong></summary>\n\n"
                r"\| Benchmark \| Base \| Head \| Delta \| Status \|\n[^\n]+\n((?:\|[^\n]+\n)+)", markdown):
            for line in table.splitlines():
                bench, _, _, _, status = (cell.strip() for cell in line.strip("|").split("|"))
                statuses[backend, bench, feature] = status
        if not threshold or len(statuses) != summary["count"]:
            raise ValueError(f"Incomplete {backend} benchmark table")
        results.append(BackendReport(backend, counts, float(threshold[1]), statuses))
    return results


def job_footer(run, jobs, final=True):
    now = datetime.now(timezone.utc).isoformat()
    timed = [(seconds(job["started_at"], job.get("completed_at") or now), job) for job in jobs
             if job.get("started_at") and (job.get("completed_at") or (not final and job.get("status") == "in_progress"))]
    timing_label = "Workflow runner time" if final else "Workflow runner time so far"
    if not timed:
        return f"[{timing_label} unavailable]({run['html_url']}) · Slowest job unavailable"
    duration, slowest = max(timed, key=lambda pair: pair[0])
    # GitHub expands the whole build matrix into the job display name.
    name = slowest["name"].split(" / ")
    job_name = name[-1].split(" (")[0]
    if len(name) > 1:
        scope = re.fullmatch(r"[^()]+ \(([^()]+)\)", name[0])
        if scope:
            job_name = f"{scope[1].title()} {job_name}"
    side = re.search(r" \([a-f\d]+-(base|head),", name[-1])
    if side:
        job_name += f", {side[1]}"
    total = sum(duration for duration, _ in timed)
    return (f"[{timing_label} **{duration_text(total)}**]({run['html_url']}) · "
            f"[Slowest job **{duration_text(duration)}** ({label(job_name)})]({slowest.get('html_url', run['html_url'])})")


def duration_text(value):
    return f"{value / 60:.0f} min" if value >= 60 else f"{value:.0f} s"


def comparison_table(raw, measured, statuses):
    rows = ["<details><summary>Benchmark comparisons</summary>", "",
            "| Benchmark | Backend | Features | Base | Head | Change | Status |",
            "| --- | --- | --- | ---: | ---: | ---: | --- |"]
    for key, item in sorted(raw.items()):
        values = [f"{v:,.2f}" if isinstance(v, (float, int)) and math.isfinite(v) else "—"
                  for v in (item.get("base_total"), item.get("head_total"))]
        delta = f"{measured[key]:+.2f}%" if key in measured else "—"
        backend, bench, feature = key
        cells = (bench, backend, feature, *values, delta, statuses.get(key, "unavailable"))
        rows.append("| " + " | ".join(label(cell) for cell in cells) + " |")
    rows += ["", "Per-metric breakdowns are in **Complete evidence**.", "", "</details>"]
    table = "\n".join(rows)
    # Leave room for the verdict, alerts and evidence link without cutting
    # Markdown tables or disclosure tags at GitHub's comment size limit.
    return table if len(table) <= 50000 else "All benchmark comparisons are in **Complete evidence**."


def compact_comment(run, jobs, results, lanes, *, expected, scope_states=None, problems=(), final=True,
                    expected_cases=None):
    """An empty expected target set confirms an empty selection; None marks a missing plan."""
    scope_states = scope_states or {}
    totals = defaultdict(Counter)
    thresholds = defaultdict(set)
    statuses = {}
    unique_lanes = {frozenset(lane.statuses): lane for lane in lanes}
    for lane in unique_lanes.values():
        totals[lane.backend].update(lane.counts)
        thresholds[lane.backend].add(lane.threshold)
        statuses.update(lane.statuses)

    raw = {(item.get("backend", "unknown"), item.get("benchmark_name", "unknown"), item.get("feature_name", "")): item
           for item in results}
    measured = {key: item["delta_pct"] for key, item in raw.items()
                if statuses.get(key) not in {"🔴 error", "⚪ missing"}
                and not any(item.get(field) for field in ("base_error", "head_error", "base_missing", "head_missing"))
                and isinstance(item.get("delta_pct"), (int, float)) and math.isfinite(item["delta_pct"])}
    observed = {key[:2] for key in raw}
    missing = (expected or set()) - observed
    if expected_cases is not None:
        missing.update(key[:2] for key in expected_cases - raw.keys())
    incomplete = (expected is None or expected != observed or missing or problems
                  or len(measured) != len(raw) or set(raw) != set(statuses))
    passed = sum(state == "passed" for state in scope_states.values())
    issues = [f"{scope} {state}" for scope, state in scope_states.items() if state != "passed"]
    counts = sum(totals.values(), Counter())
    unaccepted = counts["regressions"] - counts["accepted_regressions"]
    if incomplete:
        verdict = "Results incomplete"
    elif not expected:
        verdict = "No benchmarks selected"
    elif unaccepted:
        verdict = f"{unaccepted} unaccepted regression{'s' if unaccepted != 1 else ''}"
    elif counts["accepted_regressions"]:
        verdict = "All regressions accepted"
    elif issues or run.get("conclusion") not in (None, "success"):
        verdict = "Performance checks incomplete"
    else:
        verdict = "0 regressions above threshold"
    rows = [f"## Performance · {verdict}", ""]
    if issues or run.get("conclusion") not in (None, "success"):
        rows += [" · ".join([f"**Workflow {escape(run.get('conclusion') or 'unavailable')}**", *issues]), ""]
    if missing or len(measured) != len(raw):
        unavailable = sorted({key[1] for key in missing} | {key[1] for key in raw.keys() - measured.keys()})
        rows += ["Missing measurements · " + short_list(unavailable), ""]
    if expected is None:
        rows += ["Benchmark selection evidence unavailable.", ""]
    elif set(raw) != set(statuses):
        rows += ["Benchmark verdicts and measurements could not be matched for every comparison.", ""]
    if problems:
        rows += ["Some evidence could not be read. See **Complete evidence** for the affected artifacts.", ""]
    for heading, state in (("Unaccepted regressions", "🔴 regression"), ("Accepted regressions", "🟠 accepted regression")):
        affected = [f"{key[1]} ({measured[key]:+.2f}%)" for key in sorted(measured, key=measured.get, reverse=True)
                    if statuses.get(key) == state]
        if affected:
            rows += [heading + " · " + short_list(affected), ""]
    if raw or expected or scope_states:
        summary = []
        if raw or expected:
            summary.extend([f"{len(measured)} benchmarks measured", f"{counts['improved']} improved" if lanes else "verdicts unavailable"])
        if scope_states:
            summary.append(f"{passed}/{len(scope_states)} scopes passed")
        rows += [" · ".join([*summary, f"`{run['head_sha'][:7]}`"]), ""]
    if totals:
        rows += ["| Backend | Measured | Improved | Unaccepted | Accepted | Threshold |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for backend in sorted(totals):
            count = totals[backend]
            limits = ", ".join(f"{value:g}%" for value in sorted(thresholds[backend]))
            rows.append(f"| {backend.title()} | {sum(key[0] == backend for key in measured)} | {count['improved']} | "
                        f"{count['regressions'] - count['accepted_regressions']} | {count['accepted_regressions']} | {limits} |")
        rows.append("")
    if measured and not unaccepted:
        changes = []
        slowest = max(measured, key=measured.get)
        if measured[slowest] > 0:
            changes.append(f"Largest slowdown {label(slowest[1])} **{measured[slowest]:+.2f}%**")
        fastest = min(measured, key=measured.get)
        if measured[fastest] < 0:
            changes.append(f"Largest improvement {label(fastest[1])} **{measured[fastest]:+.2f}%**")
        if changes:
            rows += [" · ".join(changes), ""]
    if raw:
        rows += [comparison_table(raw, measured, statuses), ""]
    return "\n".join([*rows, job_footer(run, jobs, final)])


def short_list(items):
    return ", ".join(label(item) for item in items[:3]) + (f" and {len(items) - 3} more" if len(items) > 3 else "")


def action_comment(directory, context):
    """Render the native action/workflow comment, retaining the upsert history."""
    files = {path.name: json.loads(path.read_text()) for path in directory.glob("summary-*.json")}
    summaries = list(files.values())
    head = next((summary["latest"]["commit"] for summary in summaries), "")
    plan = Path(context["selection_path"]) if context.get("selection_path") else directory / "selection.json"
    selected = json.loads(plan.read_text()).get("cases") if plan.is_file() else None
    cases = None if selected is None else {
        (case["backend"], case["benchmark_name"], case["feature_name"]) for case in selected}
    raw = [dict(row, backend=summary["backend"]) for summary in summaries for row in summary["comparisons"]]
    body = compact_comment({"html_url": context["run_url"], "head_sha": head}, context["jobs"],
                           raw, lane_results(files, head), expected=None if cases is None else {case[:2] for case in cases},
                           expected_cases=cases, final=False)
    body += f" · [Complete evidence]({context['evidence_url']})\n"
    for summary in summaries:
        history = json.dumps({"history": summary["history"]}, separators=(",", ":")).replace("<", "\\u003c")
        body += f"\n<!-- {summary['backend']}-history: {history} -->\n"
    return body


def final_comment(context):
    """Render a completed caller workflow from its selected targets and lane artifacts."""
    run = context["run"]
    lanes = []
    problems = list(context.get("problems", []))
    for files in context["lanes"]:
        try:
            lanes.extend(lane_results(files, run["head_sha"]))
        except (KeyError, TypeError, ValueError) as error:
            problems.append(f"Benchmark verdict unavailable: {error}")
    expected = context["expected"]
    if expected is not None:
        expected = {tuple(target) for target in expected}
    comment = compact_comment(run, context["jobs"], context["results"], lanes, expected=expected,
                              scope_states=context.get("scope_states"), problems=problems)
    return {"comment": comment, "problems": problems}


if __name__ == "__main__":
    if sys.argv[1:] == ["--final"]:
        print(json.dumps(final_comment(json.load(sys.stdin))))
    else:
        print(action_comment(Path(sys.argv[1]), json.load(sys.stdin)), end="")

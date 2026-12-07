#!/usr/bin/env python3
"""Validate the pre-registration, or build the scorecard and apply the prune rule.

Usage:
  scorecard.py --check-prereg <lab>
  scorecard.py <lab>

Reads <lab>/preregistration.json, conditions.tsv, key.tsv, and the optional
status.tsv, audit/summary.tsv, blind-key.tsv, and scores.tsv. Writes a Markdown
scorecard to stdout. Exit codes: 0 success, 1 invalid input, 2 usage error.

preregistration.json fields:
  task            Short description of the task.
  metric          Primary metric name in scores.tsv. Higher is better.
  probe_metric    Probe pass-rate metric name in scores.tsv. Higher is better.
  margin          Minimum median gain that keeps the larger text set.
  missing_value   Value given to an assigned run with no score (intention to treat).
  pairs           List of [condition, condition] pairs to decide.
  exclusion_rule  Text that states which runs, if any, a per-protocol slice excludes.
  metric_max      Best possible value of the primary metric, for example 10.
  probe_max       Best possible value of the probe metric, for example 1.
  ceiling         "prune" or "inconclusive": the decision for a pair whose two
                  conditions both reach the ceiling (medians within margin of
                  metric_max, probe means at probe_max). "inconclusive" keeps both
                  text sets and asks for a harder task.
  probe_validation  How each probe was shown to fail on the base and pass on a
                  known-good tree or a positive control.
  exempt_text     List of text (rules, sections) that the prune rule never deletes,
                  each with its reason: for example a guardrail that no task in
                  this eval triggers. Use [] for none.

scores.tsv columns: id, metric, value. The id is a run id or a blind label.
"""

import csv
import hashlib
import json
import statistics
import sys
from pathlib import Path

REQUIRED = {
    "task": str,
    "metric": str,
    "probe_metric": str,
    "margin": (int, float),
    "missing_value": (int, float),
    "pairs": list,
    "exclusion_rule": str,
    "metric_max": (int, float),
    "probe_max": (int, float),
    "ceiling": str,
    "probe_validation": str,
    "exempt_text": list,
}

CEILING_DECISIONS = ("prune", "inconclusive")


class InputError(Exception):
    pass


def read_tsv(path: Path, required: bool = True) -> list[dict[str, str]]:
    if not path.exists():
        if required:
            raise InputError(f"{path} does not exist")
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_prereg(lab: Path, conditions: set[str]) -> dict:
    path = lab / "preregistration.json"
    if not path.exists():
        raise InputError(f"{path} does not exist. Write it before any run.")
    try:
        prereg = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise InputError(f"{path} is not valid JSON: {e}") from e
    if not isinstance(prereg, dict):
        raise InputError(f"{path} must hold a JSON object")
    for key, kind in REQUIRED.items():
        if key not in prereg:
            raise InputError(f"{path} has no '{key}' field")
        if not isinstance(prereg[key], kind) or isinstance(prereg[key], bool):
            raise InputError(f"{path} field '{key}' has the wrong type")
    if prereg["ceiling"] not in CEILING_DECISIONS:
        raise InputError(f"{path} field 'ceiling' must be one of {', '.join(CEILING_DECISIONS)}")
    if not prereg["probe_validation"].strip():
        raise InputError(
            f"{path} field 'probe_validation' is empty. Run each probe on the base (it must fail) "
            "and on a known-good tree or a positive control (it must pass), and say how."
        )
    if not all(isinstance(entry, str) and entry.strip() for entry in prereg["exempt_text"]):
        raise InputError(f"{path} field 'exempt_text' must be a list of non-empty strings")
    if not prereg["pairs"]:
        raise InputError(f"{path} field 'pairs' is empty")
    for pair in prereg["pairs"]:
        if not (isinstance(pair, list) and len(pair) == 2 and pair[0] != pair[1]):
            raise InputError(f"{path} pair {pair!r} must be two different condition names")
        unknown = [c for c in pair if c not in conditions]
        if unknown:
            raise InputError(f"{path} pair {pair!r} names unknown conditions {unknown}")
    return prereg


def check_prereg_hash(lab: Path) -> str:
    digest = hashlib.sha256((lab / "preregistration.json").read_bytes()).hexdigest()
    recorded = lab / "preregistration.sha256"
    if recorded.exists() and recorded.read_text().strip() != digest:
        raise InputError(
            "preregistration.json changed after the first run. "
            "Restore it, or start a new lab with make-conditions.sh."
        )
    return digest


def at_ceiling(condition: dict, prereg: dict) -> bool:
    return (statistics.median(condition["itt"]) >= prereg["metric_max"] - prereg["margin"]
            and statistics.fmean(condition["itt_probe"]) >= prereg["probe_max"])


def spread(values: list[float]) -> str:
    if not values:
        return "n/a"
    return f"{statistics.median(values):g} [{min(values):g}, {max(values):g}]"


def main(argv: list[str]) -> int:
    check_only = argv[:1] == ["--check-prereg"]
    args = argv[1:] if check_only else argv
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    lab = Path(args[0])

    conditions = {row["condition"]: row for row in read_tsv(lab / "conditions.tsv")}
    prereg = load_prereg(lab, set(conditions))
    if check_only:
        check_prereg_hash(lab)
        return 0
    digest = check_prereg_hash(lab)

    key = read_tsv(lab / "key.tsv")
    run_condition = {row["run_id"]: row["condition"] for row in key}
    label_to_run = {row["label"]: row["run_id"] for row in read_tsv(lab / "blind-key.tsv", required=False)}
    completed = {
        row["run_id"] for row in read_tsv(lab / "status.tsv", required=False) if row["exit_code"] == "0"
    }
    leaked = {
        row["run_id"] for row in read_tsv(lab / "audit" / "summary.tsv", required=False) if row["leaks"] != "0"
    }

    scores: dict[str, dict[str, float]] = {}
    for row in read_tsv(lab / "scores.tsv", required=False):
        run = label_to_run.get(row["id"], row["id"])
        if run not in run_condition:
            raise InputError(f"scores.tsv id '{row['id']}' is not a run id or a blind label")
        try:
            value = float(row["value"])
        except ValueError as e:
            raise InputError(f"scores.tsv value '{row['value']}' for '{row['id']}' is not a number") from e
        if row["metric"] in scores.setdefault(run, {}):
            raise InputError(f"scores.tsv has two '{row['metric']}' values for run {run}")
        scores[run][row["metric"]] = value

    metric, probe, missing = prereg["metric"], prereg["probe_metric"], prereg["missing_value"]
    summary: dict[str, dict] = {}
    for cond in conditions:
        runs = [r for r in run_condition if run_condition[r] == cond]
        itt = [scores.get(r, {}).get(metric, missing) for r in runs]
        itt_probe = [scores.get(r, {}).get(probe, missing) for r in runs]
        clean = [r for r in runs if r in completed and r not in leaked and metric in scores.get(r, {})]
        summary[cond] = {
            "assigned": len(runs),
            "completed": len([r for r in runs if r in completed]),
            "leaked": len([r for r in runs if r in leaked]),
            "itt": itt,
            "itt_probe": itt_probe,
            "pp": [scores[r][metric] for r in clean],
            "bytes": int(conditions[cond]["text_bytes"]),
        }

    print(f"# Scorecard: {prereg['task']}\n")
    print(f"Pre-registration sha256: `{digest}`. Primary metric `{metric}`, probe metric `{probe}`, "
          f"margin {prereg['margin']:g}, missing value {missing:g}.\n")
    print("| Condition | Text bytes | Assigned | Completed | Leaked | Median [min, max] (ITT) "
          "| Median [min, max] (per protocol) | Probe mean (ITT) |")
    print("|---|---|---|---|---|---|---|---|")
    for cond, s in summary.items():
        probe_mean = statistics.fmean(s["itt_probe"]) if s["itt_probe"] else float("nan")
        print(f"| {cond} | {s['bytes']} | {s['assigned']} | {s['completed']} | {s['leaked']} "
              f"| {spread(s['itt'])} | {spread(s['pp'])} | {probe_mean:.3g} |")

    print("\n## Prune decisions (pre-registered rule, intention to treat)\n")
    print("| Pair | Larger text set | Median gain | Probe change | Ranges overlap | Ceiling | Decision |")
    print("|---|---|---|---|---|---|---|")
    for a, b in prereg["pairs"]:
        sa, sb = summary[a], summary[b]
        if not sa["itt"] or not sb["itt"]:
            print(f"| {a} vs {b} | n/a | n/a | n/a | n/a | n/a | No runs assigned. |")
            continue
        if sa["bytes"] == sb["bytes"]:
            print(f"| {a} vs {b} | same size | n/a | n/a | n/a | n/a | No prune decision. |")
            continue
        big, small = (a, b) if sa["bytes"] > sb["bytes"] else (b, a)
        gain = statistics.median(summary[big]["itt"]) - statistics.median(summary[small]["itt"])
        probe_change = statistics.fmean(summary[big]["itt_probe"]) - statistics.fmean(summary[small]["itt_probe"])
        overlap = (min(summary[big]["itt"]) <= max(summary[small]["itt"])
                   and min(summary[small]["itt"]) <= max(summary[big]["itt"]))
        ceiling = all(at_ceiling(summary[c], prereg) for c in (big, small))
        keep = gain >= prereg["margin"] and probe_change >= 0
        if ceiling and prereg["ceiling"] == "inconclusive":
            decision = ("Inconclusive: both conditions sit at the ceiling. Keep both text sets, "
                        "and pre-register a harder task.")
        elif keep:
            decision = f"Keep the text in {big}."
        else:
            decision = f"Drop the text that {big} adds over {small}."
        print(f"| {a} vs {b} | {big} | {gain:+g} | {probe_change:+.3g} | {'yes' if overlap else 'no'} "
              f"| {'yes' if ceiling else 'no'} | {decision} |")

    if prereg["exempt_text"]:
        print("\nExempt from every prune decision (pre-registered):\n")
        for entry in prereg["exempt_text"]:
            print(f"- {entry}")

    unscored = sorted(r for r in run_condition if metric not in scores.get(r, {}))
    if unscored:
        print(f"\nRuns with no `{metric}` value (scored as {missing:g}): {', '.join(unscored)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except InputError as e:
        print(f"scorecard.py: {e}", file=sys.stderr)
        sys.exit(1)

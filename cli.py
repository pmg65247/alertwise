#!/usr/bin/env python3
"""Command line interface for Alertwise.

Examples:
    python cli.py imatinib
    python cli.py "CC(=O)Oc1ccccc1C(=O)O"
    python cli.py --json doxorubicin
    python cli.py --library
    python cli.py --table
"""

from __future__ import annotations

import argparse
import json
import sys

from alertwise.engine import AnalysisError, analyze, boot_payload, library_alerts

TABLE_MOLECULES = [
    "nitrofurantoin",
    "caffeine",
    "warfarin",
    "doxorubicin",
    "curcumin",
    "imatinib",
    "atorvastatin",
    "amoxicillin",
    "aspirin",
    "sulfasalazine",
    "artemether",
    "bortezomib",
    "zidovudine",
    "orlistat",
    "plerixafor",
    "ibrutinib",
    "phenytoin",
    "rifampicin",
]


def format_result(result: dict) -> str:
    q = result["query"]
    lines = []
    lines.append(f"{q['resolved_name']} ({result['formula']}, {result['molecular_weight']} g/mol, {result['heavy_atoms']} heavy atoms)")
    lines.append(f"Source: {q['source_label']}")
    lines.append(f"SMILES: {result['smiles']}")
    lines.append("")
    alerts = result["alerts"]
    if not alerts:
        lines.append(f"No alerts in this {result['summary']['alert_total']}-pattern teaching set.")
        lines.append("Not a safety verdict: no alerts does not mean the compound is harmless.")
        return "\n".join(lines)
    lines.append(f"{len(alerts)} alert{'s' if len(alerts) != 1 else ''} to examine:")
    for index, alert in enumerate(alerts, 1):
        lines.append("")
        lines.append(f"[{index}] {alert['title']}  ({alert['set']} / {alert['category']})")
        lines.append(f"    What it is: {alert['what']}")
        lines.append(f"    Why it matters: {alert['why']}")
        lines.append(f"    What chemists change: {alert['change']}")
        lines.append(
            f"    Reality check: {alert['drug_count']} of {alert['drug_total']} "
            f"FDA-approved ingredient records ({alert['drug_percent']:.1f}%)"
        )
        examples = ", ".join(ex["name"] for ex in alert["examples"])
        if examples:
            lines.append(f"    Also found in: {examples}")
        lines.append(f"    Pattern: {alert['rdkit_set']} / {alert['rdkit_name']}  |  {alert['set_url']}")
    lines.append("")
    lines.append("Not a safety verdict. An alert is a reason to look closer, never proof that a compound is toxic.")
    lines.append("Counts come from the DrugCentral FDA snapshot dated " + result["summary"]["snapshot_date"] + ".")
    return "\n".join(lines)


def format_table() -> str:
    lines = [
        "| Molecule | Formula | Alerts found | Matched patterns (sites) |",
        "|---|---|---:|---|",
    ]
    for name in TABLE_MOLECULES:
        result = analyze(name)
        alerts = result["alerts"]
        matched = ", ".join(
            f"{a['title']} ({a['match_label']})" for a in alerts
        ) if alerts else "None in this teaching set"
        lines.append(
            f"| {result['query']['resolved_name']} | {result['formula']} | {len(alerts)} | {matched} |"
        )
    return "\n".join(lines)


def format_library() -> str:
    boot = boot_payload()["meta"]
    lines = [
        f"Alertwise teaching set: {boot['alert_total']} patterns, {boot['drug_total']} FDA-approved ingredient records in the DrugCentral snapshot ({boot['snapshot_date']}).",
        "",
    ]
    for alert in library_alerts():
        lines.append(
            f"{alert['set']:5}  {alert['drug_count']:3}/{alert['drug_total']}  "
            f"{alert['category']:19}  {alert['title']}  [{alert['rdkit_name']}]"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a SMILES string or compound name for plain-English structural alerts.")
    parser.add_argument("input", nargs="?", help="compound name or SMILES string")
    parser.add_argument("--json", action="store_true", help="print the full result as JSON (without the SVG drawing)")
    parser.add_argument("--library", action="store_true", help="list the 23 alert patterns and their drug counts")
    parser.add_argument("--table", action="store_true", help="scan the built-in test molecules and print a Markdown table")
    args = parser.parse_args()

    if args.library:
        print(format_library())
        return 0
    if args.table:
        print(format_table())
        return 0
    if not args.input:
        parser.print_help()
        return 2
    try:
        result = analyze(args.input)
    except AnalysisError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return 2
    if args.json:
        short = {k: v for k, v in result.items() if k != "svg"}
        print(json.dumps(short, indent=2, ensure_ascii=False))
    else:
        print(format_result(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

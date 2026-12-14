from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from .loader import load_csv, scan_directory
from .report import summary, write_report
from .rules import RULES, run_rules


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spcheck", description="SharePoint Online migration pre-check")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--csv", help="inventory CSV (columns: path,size_bytes,type)")
    src.add_argument("--scan", help="scan a local or mapped folder")
    p.add_argument("--base-length", type=int, default=0,
                   help="chars used by the destination, e.g. len('/sites/Policies/Shared Documents')")
    p.add_argument("--rules", nargs="+", choices=sorted(RULES),
                   help="run only these rules")
    p.add_argument("--out", help="write full report to .html, .csv or .json")
    p.add_argument("--open", action="store_true",
                   help="open the .html report in your browser")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        items = load_csv(args.csv) if args.csv else scan_directory(
            Path(args.scan))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    issues = run_rules(items, args.base_length, set(
        args.rules) if args.rules else None)
    print(summary(issues, len(items)))
    if args.out:
        write_report(issues, args.out, len(items))
        print(f"Report written to {args.out}")
        if args.open and args.out.lower().endswith((".html", ".htm")):
            webbrowser.open(Path(args.out).resolve().as_uri())
    return 1 if any(i.severity.value == "error" for i in issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())

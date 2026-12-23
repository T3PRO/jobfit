"""Command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .match import Report, compare
from .models import ModelError, make_model
from .resume import Resume, read_resume, read_text
from .rewrite import rewrite

TITLES = {"missing": "Not in your resume", "partly": "Only partly", "shown": "Your resume shows"}


def as_markdown(report: Report, resume: Resume) -> str:
    must = [match for match in report.matches if match.required]
    shown = sum(match.verdict == "shown" for match in must)
    parts = [f"{shown} of {len(must)} required points are clearly shown.\n"]
    for verdict, title in TITLES.items():
        found = [match for match in report.matches if match.verdict == verdict]
        if not found:
            continue
        parts.append(f"## {title}\n")
        for match in sorted(found, key=lambda m: not m.required):
            extra = "" if match.required else " (nice to have)"
            note = f": {match.note}" if match.note else ""
            parts.append(f"- **{match.requirement}**{extra}{note}")
            parts += [f"  - line {n + 1}: {resume.lines[n]}" for n in match.lines]
        parts.append("")
    if report.ignored:
        parts.append("Not in the job post, so left out: " + "; ".join(report.ignored))
    return "\n".join(parts).rstrip() + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("resume", type=Path, help="PDF or text file")
    common.add_argument("--provider", choices=["ollama", "claude"], default="ollama")
    common.add_argument("--model")
    parser = argparse.ArgumentParser(prog="jobfit", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", parents=[common], help="compare with a job post")
    check.add_argument("post", type=Path)
    again = commands.add_parser("rewrite", parents=[common], help="improve one line")
    again.add_argument("line", type=int, help="the number that 'check' shows")
    again.add_argument("requirement")
    lines = commands.add_parser("lines", help="show how the resume is read, with years")
    lines.add_argument("resume", type=Path)
    args = parser.parse_args(argv)
    try:
        resume = read_resume(read_text(args.resume))
        if args.command == "lines":
            print("\n".join(f"{n:3} {line}" for n, line in enumerate(resume.lines, 1)))
            print(f"\n{len(resume.jobs)} jobs, {resume.years():g} years of work")
            return 0
        model = make_model(args.provider, args.model)
        if args.command == "check":
            print(as_markdown(compare(read_text(args.post), resume, model), resume))
            return 0
        found = rewrite(args.line - 1, args.requirement, resume, model)
        print(found.text)
        if found.invented:
            print(f"\nDo not use it. Not in your resume: {', '.join(found.invented)}")
            return 1
    except (OSError, ValueError, ModelError) as error:
        print(f"jobfit: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Compares the verdicts with the expected ones for six invented resumes and posts.

The four cases of the set "first" were used to improve the program. The two in "new" were written
afterwards, and the program was not changed after them.

The worst mistake is a skill that is "shown" although the resume does not have it.

    uv run python evals/run.py
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from datetime import date
from pathlib import Path

from jobfit import compare, read_resume
from jobfit.models import make_model

HERE = Path(__file__).parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["ollama", "claude"], default="ollama")
    parser.add_argument("--model")
    parser.add_argument("--output", type=Path, default=HERE / "results" / "model.json")
    args = parser.parse_args()
    model = make_model(args.provider, args.model)
    sets: dict[str, Counter[str]] = {"first": Counter(), "new": Counter()}
    rows = []
    for case in json.loads((HERE / "cases.json").read_text()):
        started = time.perf_counter()
        counts = sets[case["set"]]
        resume = read_resume("\n".join(case["resume"]), date(2027, 1, 15))
        report = compare("\n".join(case["post"]), resume, model)
        for words, right in case["expected"].items():
            match = next(
                (m for m in report.matches if words.lower() in m.requirement.lower()), None
            )
            got = match.verdict if match else "not found"
            counts["points"] += 1
            counts["same verdict"] += got == right
            counts["requirement not found"] += got == "not found"
            counts["shown, but it is missing"] += got == "shown" and right == "missing"
            counts["too good"] += (right, got) in (("missing", "partly"), ("partly", "shown"))
            counts["too strict"] += (right, got) in (
                ("shown", "partly"),
                ("shown", "missing"),
                ("partly", "missing"),
            )
            rows.append({"case": case["name"], "point": words, "right": right, "got": got})
            if match:
                rows[-1] |= {"note": match.note, "lines": [resume.lines[n] for n in match.lines]}
        print(case["name"], f"{time.perf_counter() - started:.0f} s", dict(counts), flush=True)
    args.output.write_text(
        json.dumps({"model": model.name, **sets, "rows": rows}, indent=1, ensure_ascii=False) + "\n"
    )
    for row in rows:
        if row["got"] != row["right"]:
            print(row)


if __name__ == "__main__":
    main()

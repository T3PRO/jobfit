"""Reads a resume and counts years. Counting is done by code, because models count badly."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path

MONTHS = {
    name: number
    for number, name in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)
}
_MONTH = r"(?:(?P<{0}m>[A-Za-z]{{3,9}})\.?,?\s+|(?P<{0}n>\d\d?)/)?(?P<{0}y>(?:19|20)\d\d)"
RANGE = re.compile(
    _MONTH.format("a")
    + r"\s*(?:-|\u2013|\u2014|to|until)\s*(?:"
    + _MONTH.format("b")
    + r"|(?P<now>present|now|today|current))",
    re.IGNORECASE,
)
HEADINGS = re.compile(
    r"^\W*(education|studies|courses|training|certificat\w*|skills|languages|projects|interests|"
    r"hobbies|references|summary|profile)\b.{0,20}$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Job:
    first: int
    """Month number, counted from the year 0."""
    end: int
    """The first month after the job."""
    lines: range


@dataclass(frozen=True)
class Resume:
    lines: tuple[str, ...]
    today: date

    def _month(self, name: str | None, number: str | None, year: str, default: int) -> int:
        month = MONTHS.get(name[:3].lower(), default) if name else int(number or default)
        return int(year) * 12 + min(max(month, 1), 12) - 1

    @cached_property
    def jobs(self) -> tuple[Job, ...]:
        """Each line with two dates starts a job. It ends at the next job or the next heading."""
        starts: list[tuple[int, int, int]] = []
        heading = ""
        ends = []
        for n, line in enumerate(self.lines):
            if HEADINGS.match(line):
                heading = line.lower()
                ends.append(n)
            elif re.match(
                r"^\W*(work|professional|employment|experience|career)\b.{0,20}$", line, re.I
            ):
                heading = ""
                ends.append(n)
            elif found := RANGE.search(line):
                ends.append(n)
                if heading:
                    continue  # years at a school are not years at work
                first = self._month(found["am"], found["an"], found["ay"], 1)
                if found["now"]:
                    end = self.today.year * 12 + self.today.month
                else:
                    end = self._month(found["bm"], found["bn"], found["by"], 12) + 1
                if first < end:
                    starts.append((n, first, end))
        ends.append(len(self.lines))
        return tuple(
            Job(first, end, range(n, next(stop for stop in ends if stop > n)))
            for n, first, end in starts
        )

    def jobs_with(self, words: Iterable[str]) -> list[Job]:
        """The jobs that mention one of the words, or all jobs if there are no words."""
        words = list(words)
        texts = {job: " ".join(self.lines[n] for n in job.lines) for job in self.jobs}
        return [
            j for j, text in texts.items() if not words or any(mentions(text, w) for w in words)
        ]

    def years(self, words: Iterable[str] = ()) -> float:
        """Years at work, or only in jobs that mention one of the words. Overlaps count once."""
        months: set[int] = set()
        for job in self.jobs_with(words):
            months.update(range(job.first, job.end))
        return round(len(months) / 12, 1)


def mentions(text: str, word: str) -> bool:
    """As a whole word: Java is not in JavaScript."""
    return bool(re.search(rf"(?<![\w+#]){re.escape(word)}(?![\w+#])", text, re.IGNORECASE))


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        return data.decode("utf-8", "replace")
    from io import BytesIO

    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        text = "\n".join(page.extract_text() for page in PdfReader(BytesIO(data)).pages)
    except PyPdfError as error:
        raise ValueError(f"{path.name} cannot be read: {error}") from error
    if not text.strip():
        raise ValueError(f"{path.name} has no text. Is it a scan?")
    return text


def read_resume(text: str, today: date | None = None) -> Resume:
    lines = tuple(" ".join(line.split()) for line in text.splitlines() if line.strip())
    if not lines:
        raise ValueError("the resume is empty")
    return Resume(lines, today or date.today())

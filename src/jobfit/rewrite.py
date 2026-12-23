"""Writes one line of the resume again for a job. New facts are not allowed."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from .match import _ask, names_in
from .models import Model
from .resume import Resume, mentions

SYSTEM = """You improve one line of a resume so that it answers a requirement better.

- Use only facts from this line and from the other lines of the resume.
- Never add a product, a number, a result, a title or a responsibility that is not there.
- Never copy a skill from the requirement if the resume does not have it.
- At most 30 words. Start with a verb. No empty words such as "passionate" or "results-driven".
- If the line has nothing to do with the requirement, return it without changes."""


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line: str


@dataclass(frozen=True)
class Suggestion:
    text: str
    invented: tuple[str, ...]
    """Names and numbers that are not in the resume. Do not use the line if there are any."""


def invented(text: str, resume: Resume) -> tuple[str, ...]:
    whole = " ".join(resume.lines)
    numbers = re.findall(r"\d+(?:[.,]\d+)*", text)
    known = set(re.findall(r"\d+(?:[.,]\d+)*", whole))
    names = [name for name in names_in(text) if not mentions(whole, name)]
    if names and text.startswith(names[0]) and names[0][1:].islower():
        names.pop(0)  # the first word of a sentence is always written like a name
    return tuple(dict.fromkeys([*names, *(n for n in numbers if n not in known)]))


def rewrite(line: int, requirement: str, resume: Resume, model: Model) -> Suggestion:
    if not 0 <= line < len(resume.lines):
        raise ValueError(f"there is no line {line + 1}")
    others = "\n".join(resume.lines)
    text = (
        f"Line: {resume.lines[line]}\n\nRequirement: {requirement}\n\nThe whole resume:\n{others}"
    )
    reply = " ".join(_ask(model, SYSTEM, text, Reply).line.split())
    return Suggestion(reply, invented(reply, resume))

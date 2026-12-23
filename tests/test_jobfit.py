import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from jobfit import compare, read_resume, rewrite
from jobfit.cli import as_markdown, main
from jobfit.match import Requirement, find_requirements, judge, names_in
from jobfit.models import ModelError
from jobfit.resume import mentions, read_text

EXAMPLES = Path(__file__).parent.parent / "examples"
TODAY = date(2027, 1, 15)
RESUME = read_resume((EXAMPLES / "resume.txt").read_text(), TODAY)
POST = (EXAMPLES / "post.txt").read_text()


class Fake:
    name = "fake"

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.seen: list[str] = []

    def fill(self, system: str, text: str, schema: dict[str, Any]) -> str:
        self.seen.append(text)
        return json.dumps(self.replies.pop(0))


def line(words: str) -> int:
    """The number that the model would use for this line."""
    return next(n for n, text in enumerate(RESUME.lines, 1) if words in text)


def test_years() -> None:
    assert len(RESUME.jobs) == 2
    assert RESUME.years() == 5.5
    assert RESUME.years(["Django"]) == 2.6
    assert RESUME.years(["FastAPI"]) == 2.9
    assert RESUME.years(["FastAPI", "Django"]) == 5.5
    assert RESUME.years(["Rust"]) == 0


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("Baker 2019 - 2021", 3.0),
        ("Baker, 05/2020 \u2013 04/2021", 1.0),
        ("Baker, Sept. 2020 to Aug 2021", 1.0),
        ("Baker 2026 - present", 1.1),
        ("Baker 2020 - 2021\nCook 2021 - 2022", 3.0),
        ("Baker 2021 - 2019", 0.0),
        ("Baker since a long time", 0.0),
        ("Education\nSchool 2010 - 2020\nWork experience\nBaker 2021 - 2021", 1.0),
        ("Baker 2021 - 2021\nCourses\nBread 2022 - 2024", 1.0),
    ],
)
def test_date_forms(text: str, years: float) -> None:
    assert read_resume(text, TODAY).years() == years


def test_whole_words() -> None:
    assert mentions("I know C++, Java.", "java")
    assert mentions("I know C++, Java.", "C++")
    assert not mentions("JavaScript and C++", "Java")
    assert not mentions("JavaScript and C++", "C")


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("Experience with Kubernetes in production", ["Kubernetes"]),
        ("PostgreSQL, C++ and CI/CD", ["PostgreSQL", "C++", "CI/CD"]),
        ("Python", ["Python"]),
        ("Strong communication skills", []),
        ("Fluent English", []),
        ("Very good SQL", ["SQL"]),
        ("a completed training as a nurse", []),
    ],
)
def test_names(text: str, names: list[str]) -> None:
    assert names_in(text) == names


def test_only_requirements_from_the_post() -> None:
    reply = {
        "requirements": [
            {"quote": "Fluent  English", "required": True},
            {"quote": "fluent English", "required": True},
            {"quote": "10 years of experience with Rust", "required": True},
            {"quote": "", "required": True},
            {"quote": "You have mentored other developers", "required": False},
        ]
    }
    found, ignored = find_requirements(POST, Fake(reply))
    assert [r.quote for r in found] == ["Fluent  English", "You have mentored other developers"]
    assert ignored == ["10 years of experience with Rust"]


def one(quote: str, verdict: str, *lines: int) -> tuple[str, str, int]:
    model = Fake({"matches": [{"requirement": 1, "lines": list(lines), "verdict": verdict}]})
    (match,) = judge([Requirement(quote=quote, required=True)], RESUME, model)
    return match.verdict, match.note, len(match.lines)


def test_the_code_corrects_a_kind_model() -> None:
    api, skills = line("tracking API"), line("Python, Django")
    # A product that no cited line names cannot be "shown".
    assert one("Experience with Kubernetes", "shown", api) == (
        "partly",
        "no line has Kubernetes",
        1,
    )
    # Without a line there is no evidence, and a line that does not exist is no line.
    assert one("Fluent English", "shown") == ("missing", "", 0)
    assert one("Fluent English", "shown", 99) == ("missing", "", 0)
    assert one("Fluent English", "shown", line("English")) == ("shown", "", 1)
    assert one("Redis or Kafka", "shown", skills) == ("shown", "not mentioned: Kafka", 1)
    assert one("Kubernetes", "missing", skills) == ("missing", "", 0)


def test_years_are_counted_and_not_guessed() -> None:
    skills = line("Python, Django")
    note = "2.6 years in jobs that mention Django"
    # The lines are the jobs that were counted, also if the model names none.
    assert one("3+ years of Django", "shown", skills) == ("partly", note, 1)
    assert one("2 years of Django", "missing") == ("shown", note, 1)
    assert one("5 years of professional experience", "missing") == ("shown", "5.5 years of work", 2)
    assert one("8-10 years of experience", "shown", 5) == ("partly", "5.5 years of work", 2)
    assert one("3 years of Rust", "shown", skills) == ("missing", "no line has Rust", 0)


def test_a_requirement_without_an_answer_is_missing() -> None:
    model = Fake({"matches": []})
    (match,) = judge([Requirement(quote="Fluent English", required=True)], RESUME, model)
    assert match.verdict == "missing"


def test_report() -> None:
    model = Fake(
        {
            "requirements": [
                {"quote": "Fluent English", "required": True},
                {"quote": "Experience with Kubernetes in production", "required": True},
                {"quote": "You have mentored other developers", "required": False},
                {"quote": "Loves cats", "required": True},
            ]
        },
        {
            "matches": [
                {"requirement": 1, "lines": [line("English")], "verdict": "shown"},
                {"requirement": 2, "lines": [], "verdict": "missing"},
                {"requirement": 3, "lines": [line("interns")], "verdict": "partly"},
            ]
        },
    )
    text = as_markdown(compare(POST, RESUME, model), RESUME)
    assert text.startswith("1 of 2 required points are clearly shown.")
    assert text.index("Kubernetes") < text.index("mentored") < text.index("Fluent English")
    assert "Helped two interns" in text
    assert "Not in the job post, so left out: Loves cats" in text
    with pytest.raises(ValueError, match="no requirements"):
        compare(POST, RESUME, Fake({"requirements": []}))
    with pytest.raises(ModelError):
        compare(POST, RESUME, Fake({"wrong": 1}))


def test_rewrite_finds_inventions() -> None:
    good = Fake({"line": "Tuned PostgreSQL queries, from 9 seconds to 300 ms"})
    found = rewrite(line("PostgreSQL queries") - 1, "query tuning", RESUME, good)
    assert found.invented == ()
    bad = Fake({"line": "Tuned PostgreSQL on Kubernetes and saved 45 % for 40 partners"})
    assert rewrite(0, "Kubernetes", RESUME, bad).invented == ("Kubernetes", "45")
    with pytest.raises(ValueError, match="no line 99"):
        rewrite(98, "x", RESUME, bad)


def test_files(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="empty"):
        read_resume(" \n")
    broken = tmp_path / "a.pdf"
    broken.write_bytes(b"%PDF-1.4 broken")
    with pytest.raises(ValueError, match=r"a\.pdf"):
        read_text(broken)


def test_cli(capsys: Any, monkeypatch: Any) -> None:
    resume, post = str(EXAMPLES / "resume.txt"), str(EXAMPLES / "post.txt")
    assert main(["lines", resume]) == 0
    assert "2 jobs, " in capsys.readouterr().out
    replies = [
        {"requirements": [{"quote": "Fluent English", "required": True}]},
        {"matches": [{"requirement": 1, "lines": [line("English")], "verdict": "shown"}]},
        {"line": "Ran 900 servers"},
    ]
    monkeypatch.setattr("jobfit.cli.make_model", lambda *_: Fake(*replies))
    assert main(["check", resume, post]) == 0
    assert "1 of 1 required" in capsys.readouterr().out
    replies = replies[2:]
    assert main(["rewrite", resume, "6", "scale"]) == 1
    assert "Do not use it. Not in your resume: 900" in capsys.readouterr().out
    assert main(["check", "nothing.txt", post]) == 2

# jobfit

Compares your resume with a job post: which requirements does it show, with which lines, and what is
missing? It runs on your machine, so your resume stays there.

The output for the two example files, with a local model:

````markdown
3 of 6 required points are clearly shown.

## Not in your resume

- **Experience with Kubernetes in production**
- **Experience in a bank or a payment company** (nice to have)

## Only partly

- **4+ years of experience with Python**: 2.8 years in jobs that mention Python
  - line 4: Backend Developer, Kite Logistics March 2024 - present
- **Experience with Kafka or a similar message queue**: no line has Kafka
  - line 6: Moved the nightly reports from cron jobs to a queue in Redis

## Your resume shows

- **Very good knowledge of PostgreSQL, including query tuning**
  - line 7: Reduced the slowest PostgreSQL queries from 9 seconds to 300 ms
  - line 16: Python, Django, FastAPI, PostgreSQL, Redis, Docker, Git
- **You have been on call for a service**
  - line 8: On call every fourth week, wrote the runbooks for the tracking service
- **Fluent English**
  - line 17: Languages: Swedish (native), English (fluent)
- **You have mentored other developers** (nice to have)
  - line 12: Helped two interns to get started
````

## Why not just ask a chatbot?

Because it wants to be nice. Ask "do I fit this job?", and the answer is usually yes, with a skill that
you never mentioned. Here the model has little room for that:

- **Requirements are quotes.** A requirement that is not in the job post is thrown away.
- **Every "yes" needs a line.** No line, no yes.
- **Code checks names.** If the post wants Kubernetes and the lines do not have the word, the verdict is
  "partly" at best.
- **Code counts years.** "4+ years of Python" is calculated from the dates of the jobs that mention
  Python. Two jobs at the same time count once. Years at school do not count.

## Try it

```bash
uv sync --all-extras
ollama pull qwen3.5:4b                                       # https://ollama.com
uv run jobfit check examples/resume.txt examples/post.txt    # PDF works too
uv run jobfit lines examples/resume.txt                      # how your resume is read, with years
uv run jobfit rewrite examples/resume.txt 7 "query tuning"   # a better line, without inventions
```

`rewrite` writes one line of your resume again for a requirement. Then code compares it with the whole
resume. A new product or a new number means: do not use it. If the model wrote this, for example, you
would see:

```
Tuned PostgreSQL on Kubernetes and saved 45%

Do not use it. Not in your resume: Kubernetes, 45
```

## Results

Six invented people from different jobs. The right verdict for each requirement was written down before
the program ran. Local model `qwen3.5:4b`, on a laptop without a GPU:

| | Right verdict | Too strict | Too kind | Missing skill called "shown" |
|---|---|---|---|---|
| Four cases that I used to improve the program | 26 of 31 | 4 | 1 | **0** |
| Two new cases, program not changed after them | **15 of 16** | 1 | 0 | **0** |

- "Too kind" was a line about helping two interns. For mentoring, that is "partly", but the program said "shown".
- The mistake in the new cases: for "3 years as a systems **or** DevOps engineer", it looked for the word
  "DevOps" only. I left it in, because fixing it after the test would make the test worthless.
- The first version agreed in only 18 of 31. The model left out all eight "nice to have" points.
- One comparison takes 70 to 95 seconds.

Six cases are few, and another person could give other verdicts.

Run it: `uv run python evals/run.py`

## Limits

- It compares words on paper. It cannot say if you are good at something, and it is no chance to
  get the job. That is why there is no score in percent.
- **Do not use it to choose applicants.** It was made for the person who applies. It is not tested for
  fairness, and in many countries such software has strict rules.
- The check of names knows only words: "k8s" is not "Kubernetes" for it.
- PDF files with two columns can be read in the wrong order. `jobfit lines` shows it.
- The dates must be on the line of the job, such as `March 2024 - present`.

## Claude

`--provider claude` uses the Claude API. Then your resume leaves your machine. I have not measured it.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

## Development

```bash
uv run pytest
```

32 tests, 97% line coverage, `mypy --strict`. MIT license. All people and companies are invented.

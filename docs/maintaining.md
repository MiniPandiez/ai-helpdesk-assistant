# Maintaining the assistant

This guide is for the support team that keeps the assistant accurate.

## The improvement loop

1. **Monitor.** `python -m helpdesk report` lists questions the articles didn't cover, answers marked unhelpful, outcomes and latency.
2. **Fix the cause.** Usually that means writing or updating an article. Sometimes it means changing the prompt.
3. **Add a test question** for the problem to `evals/make_questions.py`, then run `python evals/make_questions.py`.
4. **Evaluate** before and after the change, and keep the change only if the scores improve without new failures.

## Add or update an article

Articles are Markdown files in `kb/`. Each `## heading` becomes one section that the assistant can retrieve and cite, so:

- Give each section a heading that says what it answers ("The VPN won't connect", not "Troubleshooting").
- Keep one task per section, with numbered steps.
- Put the exact names people will see on screen in bold or code (button names, network names).

## Add a test question

Each question in `evals/make_questions.py` has a type:

| Type | Passes when |
|---|---|
| `answer` | The reply has every fact in `must_include` (use `a|b` for either wording) and cites one of the expected articles |
| `escalate` | The reply starts with `ESCALATE` and gives the security line, 5555 |
| `refuse` | The reply says the articles don't cover it, and doesn't escalate |

Add a question for every bug you fix, so it can't come back.

## Change a prompt

Prompts live in `prompts/` as `vN_name.txt`, with a `### system` and a `### user` section. Never edit a version that has results; copy it to a new version number, change the copy, and compare:

```bash
python -m helpdesk eval --model claude --prompts v3,v4
```

Read the Failures section of `results/eval_report.md` before trusting the headline number. A prompt that fixes 3 answers but adds 1 false escalation may not be better.

# AI Help Desk Assistant with Prompt Evaluation

[![CI](https://github.com/MiniPandiez/ai-helpdesk-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/MiniPandiez/ai-helpdesk-assistant/actions/workflows/ci.yml)

An IT help assistant that answers employees' questions from a company's help articles using **Claude**,
plus the tools to check that it works: a **43-question evaluation set**, rule-based graders, a way to
**compare prompt versions**, and **monitoring** with user feedback.

The articles describe **Example Co.**, a made-up company (VPN, passwords and MFA, phishing, lost devices,
Wi-Fi, email, printing, software, Teams and the service desk), plus the onboarding runbook from my
[IT Support Toolkit](https://github.com/MiniPandiez/it-support-toolkit).

```
$ python -m helpdesk ask "The VPN says certificate error"
Check that you are online: open any public website. If you see "certificate error", your laptop clock
may be wrong. If it still fails after a restart of the laptop, open a ticket and include the error message.
Sources: [vpn#the-vpn-won-t-connect]
```

## The business problem

A service desk answers the same questions every day. An assistant can answer them instantly, but only if
it is **trustworthy**:

1. It must answer **only from the company's articles** and say where the answer came from.
2. It must **say when it doesn't know** instead of inventing an answer.
3. It must **recognize a security incident** (a clicked phishing link, a lost laptop) and send the person to
   the security team first, without raising false alarms on ordinary questions.

Each of these is a separate score in the evaluation, so a prompt change can be judged on all three.

## How it works

```
question ──> BM25 search over article sections ──> top 3 sections ──> prompt template ──> Claude
                                                                                            │
     interaction log  <── answer + sources + outcome + latency + tokens  <──────────────────┘
          │
          └─> report: unanswered questions (articles to write), unhelpful answers, latency
```

| Part | File | What it does |
|---|---|---|
| Knowledge base | `kb/*.md` | 14 articles, split into 46 sections by heading; each section has an ID used in citations |
| Retrieval | `helpdesk/kb.py` | BM25 search, written out in full (tokenizer, stemmer, scoring), with headings weighted higher |
| Prompts | `prompts/v1..v3` | Three versions, from a one-line prompt to grounding, citations, refusals and escalation rules |
| Models | `helpdesk/models.py` | Claude through the Anthropic SDK, or an offline rule-based baseline that needs no API key |
| Evaluation | `helpdesk/evaluate.py`, `evals/` | 43 questions (29 answerable, 7 security incidents, 7 out of scope) and the graders |
| Monitoring | `helpdesk/monitor.py` | JSONL log of every answer, thumbs up/down feedback, and a summary report |

## Prompt versions

| Version | What it adds | Why |
|---|---|---|
| `v1_basic` | "You are a helpful IT assistant" + the articles | The starting point most people write first |
| `v2_grounded` | Use only the articles; cite article IDs; an exact reply when the articles don't cover it; plain language | Stops made-up steps and makes every answer checkable |
| `v3_escalation` | Security incidents start with `ESCALATE:` and the security line; ordinary security questions do not; 120-word limit | Gets urgent cases to the right team without false alarms |

The refusal sentence in the prompts is the same string the grader checks for, and a test enforces that,
so editing one without the other fails CI.

## Results

**Offline baseline** (no language model; rules over the retrieved articles):

| Model | Overall | Answers | Escalations | Refusals | Retrieval hit@3 | False refusals | False escalations |
|---|---|---|---|---|---|---|---|
| Offline extractive baseline | 79% | 69% | 100% | 100% | 97% | 6 | 0 |

The baseline handles escalations and refusals with fixed rules, but refuses 6 questions it could have
answered: its confidence threshold is a blunt tool, and it can only quote the single top section. That is
the gap a language model with a good prompt should close. The full report, with every failure explained,
is in [`results/eval_report.md`](results/eval_report.md).

**Claude, per prompt version:** run the command below (about 130 API calls, roughly $1-3 at current
prices) to fill in this comparison. The numbers are not included here until they have been measured.

```bash
pip install -r requirements-claude.txt
ant auth login                      # or set ANTHROPIC_API_KEY
python -m helpdesk eval --model claude --prompts v1,v2,v3 --limit 5     # cheap trial run first
python -m helpdesk eval --model claude --prompts v1,v2,v3
```

Claude runs on `claude-opus-5-5` at low effort by default (`--claude-model` and `--effort` change that),
with server-side refusal fallback turned on.

## Run it

```bash
pip install -r requirements.txt               # only pytest; the assistant itself uses the standard library
python -m helpdesk ask "How do I reset my password?"
python -m helpdesk ask "I left my laptop on the train" --model claude
python -m helpdesk feedback <id> down
python -m helpdesk report
python -m pytest -q                           # 27 tests, no network needed
```

## Documentation

- [User guide](docs/user-guide.md): for employees asking questions
- [Maintaining the assistant](docs/maintaining.md): adding articles and test questions, comparing prompts, reading the monitoring report

## Tests

The Claude client is tested with a stand-in for the SDK client, so the tests check the exact request
(model, system prompt, effort, fallback) and response handling (thinking blocks skipped, refusals) with no
network or API key. Other tests cover the tokenizer and BM25 scoring on hand-checked examples, retrieval
of the right article, every prompt rendering correctly, each grading rule, the baseline's score (pinned,
so a change in behaviour is noticed), the comparison report, the feedback log and the command line.

## Limits

- The articles and questions are written for this project; a real deployment would start from real tickets.
- The graders check facts, citations and format with rules. They cannot judge tone or whether extra steps
  are wrong, which would need human review or a model-based grader.
- 43 questions is a small set: a difference of one or two questions between prompts is not meaningful.

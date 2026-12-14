"""Command line.

  python -m helpdesk ask "The VPN says certificate error"            # offline baseline
  python -m helpdesk ask "..." --model claude --prompt v3             # Claude
  python -m helpdesk eval                                             # offline baseline only
  python -m helpdesk eval --model claude --prompts v1,v2,v3           # compare prompt versions on Claude
  python -m helpdesk feedback <id> up|down
  python -m helpdesk report
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import evaluate, monitor
from .assistant import Assistant
from .models import DEFAULT_CLAUDE_MODEL, ClaudeModel, ExtractiveModel

LOG = Path("logs/interactions.jsonl")


def make_model(args):
    if args.model == "offline":
        return ExtractiveModel()
    return ClaudeModel(model=args.claude_model, effort=args.effort)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="helpdesk", description="IT help assistant grounded in help articles.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def model_args(p):
        p.add_argument("--model", choices=["offline", "claude"], default="offline")
        p.add_argument("--claude-model", default=DEFAULT_CLAUDE_MODEL)
        p.add_argument("--effort", default="low", choices=["low", "medium", "high", "xhigh", "max"])
        p.add_argument("--log", type=Path, default=LOG)

    p = sub.add_parser("ask", help="answer one question")
    p.add_argument("question")
    p.add_argument("--prompt", default="v3")
    model_args(p)

    p = sub.add_parser("eval", help="grade the assistant on the question set")
    p.add_argument("--prompts", default="v3", help="comma-separated prompt versions (Claude only)")
    p.add_argument("--out", type=Path, default=Path("results"))
    p.add_argument("--limit", type=int, default=None, help="only the first N questions (a cheap trial run)")
    model_args(p)

    p = sub.add_parser("feedback", help="mark a logged answer helpful or not")
    p.add_argument("id")
    p.add_argument("value", choices=["up", "down"])
    p.add_argument("--log", type=Path, default=LOG)

    p = sub.add_parser("report", help="summarize the interaction log")
    p.add_argument("--log", type=Path, default=LOG)

    args = ap.parse_args(argv)

    if args.cmd == "feedback":
        ok = monitor.InteractionLog(args.log).set_feedback(args.id, args.value)
        print("Saved." if ok else f"No logged answer with id {args.id}.")
        return 0 if ok else 1
    if args.cmd == "report":
        print(monitor.format_summary(monitor.summarize_log(monitor.InteractionLog(args.log).entries())))
        return 0

    try:
        model = make_model(args)
        log = monitor.InteractionLog(args.log)
        if args.cmd == "ask":
            a = Assistant(model, args.prompt).ask(args.question)
            entry = log.record(a)
            print(a.text)
            print(f"\n[{a.model}, prompt {a.prompt}, {a.latency_ms:.0f} ms, id {entry}: "
                  f"python -m helpdesk feedback {entry} up|down]")
            return 0

        questions = evaluate.load_questions()[: args.limit]
        prompts = ["v3"] if args.model == "offline" else args.prompts.split(",")
        results = []
        for name in prompts:
            assistant = Assistant(model, name)
            summary, grades = evaluate.run(assistant, questions, log)
            if args.model == "offline":
                assistant.prompt = assistant.prompt.__class__("none (rule-based)", "", "")
            results.append(evaluate.result_record(assistant, summary, grades))
            print(f"{assistant.model.name}, {assistant.prompt.name}: {summary['pass_rate']:.0%} passed "
                  f"({summary['input_tokens']:,} input / {summary['output_tokens']:,} output tokens)")
        print(f"Report: {evaluate.write_report(results, args.out)}")
        return 0
    except ImportError:
        print("Claude mode needs the Anthropic SDK: pip install -r requirements-claude.txt", file=sys.stderr)
        return 2
    except Exception as e:  # SDK errors (auth, rate limits, network) are reported, not shown as a traceback
        name = type(e).__name__
        if name in {"AuthenticationError", "PermissionDeniedError"}:
            print("Claude rejected the credentials. Run `ant auth login`, or set ANTHROPIC_API_KEY.", file=sys.stderr)
        elif name == "RateLimitError":
            print("Rate limited by the API even after retries. Try again in a minute.", file=sys.stderr)
        elif name == "APIConnectionError":
            print("Could not reach the Claude API. Check the network connection.", file=sys.stderr)
        else:
            raise
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

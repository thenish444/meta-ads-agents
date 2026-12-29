"""CLI: python -m meta_agents <command>

Commands:
  agents                     list the agent catalogue
  demo [--data PATH]         run every agent on sample data, enqueue approvals
  run AGENT [--data PATH]    run one agent
  approvals list             show the approval queue
  approvals approve ID       approve a queued action (human gate)
  approvals reject ID        reject a queued action

Nothing here mutates an ad account. Execution lives in meta_api.py and
is dry-run by default, triple-gated even when live.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import agents as agents_mod
from .approval import ApprovalQueue

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "sample.json"


def _load(path: str | None) -> dict:
    return json.loads(Path(path or DEFAULT_DATA).read_text())


def _print_result(result) -> None:
    print(f"\n== {result.agent} [{result.worst_severity}] — {result.summary}")
    for f in result.findings:
        print(f"   [{f.severity}] {f.message}")
    for a in result.actions:
        print(f"   -> RECOMMEND (needs approval): {a.action} on {a.target}: {a.reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="meta-ads-agents")
    parser.add_argument("--queue", default="approval_queue.json",
                        help="approval queue file (default: approval_queue.json)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("agents")
    demo = sub.add_parser("demo")
    demo.add_argument("--data")
    run = sub.add_parser("run")
    run.add_argument("agent")
    run.add_argument("--data")
    appr = sub.add_parser("approvals")
    appr.add_argument("verb", choices=["list", "approve", "reject"])
    appr.add_argument("id", nargs="?")
    args = parser.parse_args(argv)
    queue = ApprovalQueue(args.queue)

    if args.command == "agents":
        for fn in agents_mod.ALL_AGENTS:
            print(f"- {fn.__name__}: {(fn.__doc__ or '').strip().splitlines()[0]}")
        return 0

    if args.command in ("demo", "run"):
        data = _load(args.data)
        if args.command == "demo":
            results = agents_mod.run_all(data)
        else:
            fn = getattr(agents_mod, args.agent, None)
            if fn is None or fn not in agents_mod.ALL_AGENTS:
                print(f"Unknown agent {args.agent!r}. Try: meta-ads-agents agents",
                      file=sys.stderr)
                return 2
            results = [fn(data)]
        queued = 0
        for result in results:
            _print_result(result)
            queued += len(queue.enqueue_result(result))
        print(f"\n{queued} recommendation(s) queued for human approval in {args.queue}.")
        print("No ad account was touched. Review with: approvals list")
        return 0

    if args.command == "approvals":
        if args.verb == "list":
            items = queue.list()
            if not items:
                print("Approval queue is empty.")
            for i in items:
                print(f"{i['id']}  [{i['status']}]  {i['agent']}: {i['action']} "
                      f"on {i['target']} — {i['reason']}")
            return 0
        if not args.id:
            print("Provide an approval id.", file=sys.stderr)
            return 2
        item = queue.decide(args.id, approved=args.verb == "approve")
        print(f"{item['id']} -> {item['status']} "
              f"({item['action']} on {item['target']}). "
              "Execution still requires dry_run=False + confirm=True.")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

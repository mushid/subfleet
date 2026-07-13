"""subfleet CLI entry point: python3 -m subfleet <domain> <command> [options]"""

from __future__ import annotations

import argparse
import sys

from . import EXIT_ENV, __version__


def _task_dispatch(args) -> int:
    from . import cmd_task
    if args.action != "status" and not args.id:
        print("subfleet repo task: this action requires a task id", file=sys.stderr)
        return EXIT_ENV
    if args.action == "start" and not args.repos:
        print("subfleet repo task start: --repos is required", file=sys.stderr)
        return EXIT_ENV
    return cmd_task.run(args)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="subfleet",
                                description="submodule federation workspace ops + markdown knowledge base")
    p.add_argument("--version", action="version", version=f"subfleet {__version__}")

    # common args injected into every leaf command: subfleet repo drift --root X (args follow the command)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", help="workspace root (default: SUBFLEET_ROOT or upward search from cwd)")
    common.add_argument("--json", action="store_true", help="machine-readable output")

    sub = p.add_subparsers(dest="domain", required=True)

    repo = sub.add_parser("repo", help="multi-repo operations").add_subparsers(
        dest="command", required=True)

    ri = repo.add_parser("init", parents=[common],
                         help="bootstrap manifest skeleton from .gitmodules")
    ri.add_argument("--name", help="system_name (default: directory name)")
    ri.add_argument("--apply", action="store_true",
                    help="execute writes (default: preview only)")
    from . import cmd_init
    ri.set_defaults(func=cmd_init.run)

    drift = repo.add_parser("drift", parents=[common],
                            help="manifest vs reality consistency check")
    drift.add_argument("--full", action="store_true",
                       help="also delegate to workspace-drift.py (if present)")
    from . import cmd_drift
    drift.set_defaults(func=cmd_drift.run)

    sync = repo.add_parser("sync", parents=[common], help="safe update (fetch/ff-pull per repo)")
    sync.add_argument("--repair", action="store_true",
                      help="re-attach detached HEAD to declared branch when no local-only commits")
    sync.add_argument("--bump", action="store_true",
                      help="after sync, commit gitlink bumps in parent repo grouped by workspace")
    sync.add_argument("--apply", action="store_true",
                      help="execute writes (default: preview only)")
    sync.add_argument("--group", help="only process repos whose manifest workspace equals this value")
    from . import cmd_sync
    sync.set_defaults(func=cmd_sync.run)

    task = repo.add_parser("task", parents=[common], help="task-level parallelism (branch groups + worktrees)")
    task.add_argument("action", choices=["start", "status", "commit", "finish"])
    task.add_argument("id", nargs="?", help="task id (optional for status = list all)")
    task.add_argument("--repos", help="comma-separated repo names or paths (for start)")
    task.add_argument("--checkout", action="store_true",
                      help="for start: checkout mode (default: worktree mode)")
    task.add_argument("--message", "-m", help="for commit: commit message")
    task.add_argument("--apply", action="store_true",
                      help="execute writes (default: preview only)")
    task.set_defaults(func=_task_dispatch)

    merge = repo.add_parser("merge", parents=[common], help="topological cross-repo merge")
    merge.add_argument("id", help="task id")
    merge.add_argument("--into", help="parent close-out branch (default: branch_policy.default_branch)")
    merge.add_argument("--apply", action="store_true",
                       help="execute writes (default: preview only)")
    from . import cmd_merge
    merge.set_defaults(func=cmd_merge.run)

    st = repo.add_parser("status", parents=[common], help="cross-repo status glance (read-only, no fetch)")
    st.add_argument("--delegate", action="store_true",
                    help="delegate to workspace-provided scripts/submodule-status.sh")
    from . import cmd_status
    st.set_defaults(func=cmd_status.run)

    agent = sub.add_parser("agent", help="agent assets (skill/agent/hook)").add_subparsers(
        dest="command", required=True)
    ai = agent.add_parser("init", parents=[common],
                          help="install kb-surveyor/kb-bootstrap/kb-audit + gate hook script")
    ai.add_argument("--apply", action="store_true",
                    help="execute writes (default: preview only)")
    from . import cmd_agent
    ai.set_defaults(func=cmd_agent.run)

    kb = sub.add_parser("kb", help="markdown knowledge base").add_subparsers(
        dest="command", required=True)
    from .kb import cmd_drift as kb_drift
    from .kb import cmd_init as kb_init
    from .kb import cmd_lint as kb_lint

    ki = kb.add_parser("init", parents=[common], help="generate knowledge base skeleton")
    ki.add_argument("--dir", help="kb directory (default: <root>/kb)")
    ki.add_argument("--lang", choices=["zh", "en"], default="zh",
                    help="language of generated docs (default: zh)")
    ki.add_argument("--apply", action="store_true", help="execute writes (default: preview only)")
    ki.set_defaults(func=kb_init.run)

    km = kb.add_parser("map", parents=[common], help="regenerate L0 (manifest projection + tree)")
    km.add_argument("--dir", help="kb directory (default: <root>/kb)")
    km.add_argument("--depth", type=int, default=2, help="tree depth (default 2)")
    km.add_argument("--apply", action="store_true", help="execute writes (default: preview only)")
    from .kb import cmd_map as kb_map
    km.set_defaults(func=kb_map.run)

    kl = kb.add_parser("lint", parents=[common], help="knowledge card structure checks")
    kl.add_argument("--dir", help="kb directory (default: <root>/kb)")
    kl.set_defaults(func=kb_lint.run)

    kd = kb.add_parser("drift", parents=[common], help="anchor liveness scan")
    kd.add_argument("--dir", help="kb directory (default: <root>/kb)")
    kd.set_defaults(func=kb_drift.run)

    kg = kb.add_parser("gate", parents=[common], help="write gate: changed anchored files require card updates")
    kg.add_argument("--dir", help="kb directory (default: <root>/kb)")
    kg.add_argument("--paths", help="change set (root-relative paths, comma-separated)")
    kg.add_argument("--staged", action="store_true",
                    help="collect change set from root repo staging area")
    kg.add_argument("--gate", action="store_true",
                    help="hard gate: exit 1 on findings (default: remind only)")
    from .kb import cmd_gate as kb_gate
    kg.set_defaults(func=kb_gate.run)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

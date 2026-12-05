"""Scout CLI."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from ... import __version__
from ...agent.service import AgentService
from ...application import approvals as approval_service
from ...application import missions as mission_service
from ...application import sources as source_service
from ...application import tailoring
from ...application.context import open_context
from ...application.export import export_payload
from ...config import load_settings
from ...domain.errors import ScoutError
from ...log import configure
from ...store.migrate import migration_status


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure("INFO", None)
    try:
        if args.command == "init":
            return _cmd_init(args)
        if args.command == "serve":
            return _cmd_serve(args)
        if args.command == "doctor":
            return _cmd_doctor(args)
        if args.command == "delete":
            return _cmd_delete(args)
        if args.command == "restore":
            return _cmd_restore(args)
        ctx = open_context(home=Path(args.home).expanduser() if getattr(args, "home", None) else None)
        if args.command == "worker":
            return _cmd_worker(ctx, args)
        if args.command == "ask":
            return _cmd_ask(ctx, args)
        if args.command == "mission":
            return _cmd_mission(ctx, args)
        if args.command == "agent":
            return _cmd_agent(ctx, args)
        if args.command == "scan":
            return _cmd_scan(ctx, args)
        if args.command == "tailor":
            return _cmd_tailor(ctx, args)
        if args.command == "status":
            return _cmd_status(ctx, args)
        if args.command == "export":
            return _cmd_export(ctx, args)
        if args.command == "approvals":
            return _cmd_approvals(ctx, args)
        if args.command == "backup":
            return _cmd_backup(ctx, args)
        parser.print_help()
        return 2
    except ScoutError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scout", description="A private agentic career operator.")
    parser.add_argument("--version", action="version", version=f"scout {__version__}")
    parser.add_argument("--home", default=None, help="Scout data home (default: ~/.scout)")
    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="Create the local database and source registry")
    init.add_argument("--demo", action="store_true", help="Seed a small fictional demo")

    serve = sub.add_parser("serve", help="Run the local web app")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.add_argument("--no-open", action="store_true")
    serve.add_argument("--no-worker", action="store_true")

    sub.add_parser("doctor", help="Check runtime, model, database, and web build")

    worker = sub.add_parser("worker", help="Run scheduled agent goals")
    worker.add_argument("--once", action="store_true", help="Run due work once and exit")
    worker.add_argument("--interval", type=int, default=60, help="Seconds between ticks")

    ask = sub.add_parser("ask", help="Ask Scout to run an open-ended goal")
    ask.add_argument("goal")
    ask.add_argument("--mission", default="")

    mission = sub.add_parser("mission", help="Manage missions")
    mission_sub = mission.add_subparsers(dest="mission_command", required=True)
    mission_list = mission_sub.add_parser("list")
    mission_list.add_argument("--status", default="")
    mission_create = mission_sub.add_parser("create")
    mission_create.add_argument("--type", required=True)
    mission_create.add_argument("--title", required=True)
    mission_create.add_argument("--goal", required=True)
    mission_create.add_argument("--start", action="store_true")
    mission_show = mission_sub.add_parser("show")
    mission_show.add_argument("mission_id")
    mission_run = mission_sub.add_parser("run")
    mission_run.add_argument("mission_id")
    mission_run.add_argument("--step", default=None)

    agent = sub.add_parser("agent", help="Run and inspect agent runs")
    agent_sub = agent.add_subparsers(dest="agent_command", required=True)
    agent_run = agent_sub.add_parser("run")
    agent_run.add_argument("kind", choices=["daily_brief", "scan_triage", "followup", "mission_step"])
    agent_run.add_argument("--goal", default="")
    agent_run.add_argument("--mission", default="")
    agent_runs = agent_sub.add_parser("runs")
    agent_runs.add_argument("--limit", type=int, default=20)
    agent_show = agent_sub.add_parser("show")
    agent_show.add_argument("run_id")

    scan = sub.add_parser("scan", help="Scan configured fetchable sources")
    scan.add_argument("--source", default="")

    tailor = sub.add_parser("tailor", help="Create a tailored document draft")
    tailor.add_argument("job")
    tailor.add_argument("--kind", choices=["cv", "cover_letter", "both"], default="both")

    status = sub.add_parser("status", help="Show counts and mission plan")
    status.add_argument("--json", action="store_true")

    export = sub.add_parser("export", help="Write a full JSON export")
    export.add_argument("--dir", default="")

    approvals = sub.add_parser("approvals", help="List or decide approvals")
    approvals_sub = approvals.add_subparsers(dest="approval_command", required=True)
    approvals_sub.add_parser("list")
    approve = approvals_sub.add_parser("approve")
    approve.add_argument("approval_id")
    approve.add_argument("--note", default="")
    reject = approvals_sub.add_parser("reject")
    reject.add_argument("approval_id")
    reject.add_argument("--note", default="")
    execute = approvals_sub.add_parser("execute")
    execute.add_argument("approval_id")

    backup = sub.add_parser("backup", help="Create a consistent SQLite backup")
    backup.add_argument("--dir", default="")

    delete = sub.add_parser("delete", help="Delete all local Scout data")
    delete.add_argument("--yes", action="store_true", help="Skip the interactive confirmation")

    restore = sub.add_parser("restore", help="Restore the database from a Scout backup")
    restore.add_argument("path")
    restore.add_argument("--yes", action="store_true", help="Skip the interactive confirmation")
    return parser


def _cmd_init(args: argparse.Namespace) -> int:
    settings = load_settings(home=Path(args.home).expanduser() if args.home else None)
    ctx = open_context(settings=settings)
    print(f"Scout home: {settings.home}")
    print(f"Database: {settings.db_path} (schema {migration_status(ctx.db)['current']})")
    print(f"Sources: {len(ctx.jobs.list_sources())}")
    if args.demo:
        from ...application.demo import seed_demo

        result = seed_demo(ctx)
        print(f"Demo: {result['jobs']} jobs, {result['facts']} facts, mission {result['mission_id']}")
    print("Next: scout doctor && scout serve")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from ..api.app import create_app

    settings = load_settings(home=Path(args.home).expanduser() if args.home else None)
    if args.host:
        object.__setattr__(settings, "host", args.host)
    if args.port:
        object.__setattr__(settings, "port", args.port)
    app = create_app(settings)
    if settings.worker_enabled and not args.no_worker:
        from ...worker.runtime import WorkerRuntime

        WorkerRuntime(app.state.ctx).start_background(interval=60)
    if settings.open_browser and not args.no_open:
        try:
            import webbrowser

            webbrowser.open(f"http://{settings.host}:{settings.port}")
        except Exception:
            pass
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    import platform

    settings = load_settings(home=Path(args.home).expanduser() if args.home else None)
    checks = {
        "python": platform.python_version(),
        "python_supported": sys.version_info < (3, 14),
        "home": str(settings.home),
        "db": str(settings.db_path),
        "db_exists": settings.db_path.exists(),
        "dist": settings.static_dir.is_dir(),
        "model_provider": settings.ai_provider,
        "model": settings.ai_model or "deepseek-v4-flash",
    }
    try:
        import openjiuwen

        checks["openjiuwen"] = getattr(openjiuwen, "__version__", "unknown")
        checks["openjiuwen_path"] = str(Path(openjiuwen.__file__).resolve())
    except Exception as exc:
        checks["openjiuwen"] = f"ERROR: {exc}"
    try:
        ctx = open_context(settings=settings)
        checks["schema"] = migration_status(ctx.db)["current"]
        checks["facts"] = ctx.profile.fact_count()
        checks["sources"] = len(ctx.jobs.list_sources())
        checks["model_key"] = ctx.secret_meta("llm_api_key")
    except Exception as exc:
        checks["db_error"] = str(exc)
    print(json.dumps(checks, indent=2, ensure_ascii=False, default=str))
    return 0 if checks.get("python_supported") and str(checks.get("openjiuwen", "")).startswith(("0.", "1.")) else 1


def _cmd_ask(ctx, args: argparse.Namespace) -> int:
    service = AgentService(ctx)
    run = service.create_run(kind="chat", goal=args.goal, mission_id=args.mission)
    result = service.runtime.run_sync(str(run["id"]))
    print(result.output or f"status: {result.status}")
    if result.interrupt:
        print(f"\nPaused for approval. Interrupt: {result.interrupt.get('id')}")
        print("Open the web UI or use `scout approvals list`.")
    _print_trace(ctx, str(run["id"]))
    return 0 if result.status in {"succeeded", "waiting"} else 1


def _cmd_mission(ctx, args: argparse.Namespace) -> int:
    if args.mission_command == "list":
        for item in mission_service.list_missions(ctx, status=args.status):
            print(f"{item['id']}  {item['status']:<9} {item['title']}")
        return 0
    if args.mission_command == "create":
        mission = mission_service.create(ctx, type=args.type, title=args.title, goal=args.goal)
        print(mission["id"])
        if args.start:
            service = AgentService(ctx)
            run = service.mission_step(str(mission["id"]))
            result = service.runtime.run_sync(str(run["id"]))
            print(result.output or f"status: {result.status}")
        return 0
    if args.mission_command == "show":
        mission = mission_service.get(ctx, args.mission_id)
        print(json.dumps(mission, indent=2, ensure_ascii=False, default=str))
        return 0
    if args.mission_command == "run":
        service = AgentService(ctx)
        run = service.mission_step(args.mission_id, args.step)
        result = service.runtime.run_sync(str(run["id"]))
        print(result.output or f"status: {result.status}")
        _print_trace(ctx, str(run["id"]))
        return 0
    return 2


def _cmd_agent(ctx, args: argparse.Namespace) -> int:
    service = AgentService(ctx)
    if args.agent_command == "run":
        if args.kind == "daily_brief":
            run = service.create_run(kind="daily_brief", goal="Run the daily chief-of-staff review.")
        elif args.kind == "mission_step":
            if not args.mission:
                print("--mission is required for mission_step", file=sys.stderr)
                return 2
            run = service.mission_step(args.mission)
        else:
            run = service.create_run(kind=args.kind, goal=args.goal or "Run this goal.")
        if args.kind != "mission_step":
            result = service.runtime.run_sync(str(run["id"]))
            print(result.output or f"status: {result.status}")
        else:
            result = service.runtime.run_sync(str(run["id"]))
            print(result.output or f"status: {result.status}")
        _print_trace(ctx, str(run["id"]))
        return 0
    if args.agent_command == "runs":
        for run in ctx.agent.list_runs(limit=args.limit):
            print(f"{run['id']}  {run['status']:<10} {run['kind']:<14} {run['goal'][:80]}")
        return 0
    if args.agent_command == "show":
        print(json.dumps(ctx.agent.detail(args.run_id), indent=2, ensure_ascii=False, default=str))
        return 0
    return 2


def _cmd_delete(args: argparse.Namespace) -> int:
    settings = load_settings(home=Path(args.home).expanduser() if args.home else None)
    if not settings.home.exists():
        print("Nothing to delete.")
        return 0
    if not args.yes:
        answer = input(f"Delete all Scout data at {settings.home}? Type DELETE: ")
        if answer != "DELETE":
            print("Cancelled.")
            return 1
    shutil.rmtree(settings.home, ignore_errors=True)
    print(f"Deleted {settings.home}")
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    settings = load_settings(home=Path(args.home).expanduser() if args.home else None)
    source = Path(args.path).expanduser()
    if not source.is_file():
        print(f"Backup not found: {source}", file=sys.stderr)
        return 1
    with source.open("rb") as handle:
        if handle.read(16) != b"SQLite format 3\x00":
            print("That file is not a SQLite backup.", file=sys.stderr)
            return 1
    if not args.yes:
        answer = input(f"Replace {settings.db_path} with {source}? Type RESTORE: ")
        if answer != "RESTORE":
            print("Cancelled.")
            return 1
    settings.home.mkdir(parents=True, exist_ok=True)
    for suffix in ("-wal", "-shm"):
        with __import__("contextlib").suppress(FileNotFoundError):
            Path(str(settings.db_path) + suffix).unlink()
    shutil.copy2(source, settings.db_path)
    print(f"Restored {settings.db_path} from {source}")
    print("Stop and restart Scout if it is running.")
    return 0


def _cmd_worker(ctx, args: argparse.Namespace) -> int:
    from ...worker.runtime import WorkerRuntime

    worker = WorkerRuntime(ctx)
    if args.once:
        print(json.dumps(worker.run_once(), indent=2, ensure_ascii=False, default=str))
        return 0
    print(f"Scout worker running every {args.interval}s. Ctrl+C to stop.")
    worker.run_forever(interval=args.interval)
    return 0


def _cmd_scan(ctx, args: argparse.Namespace) -> int:
    if args.source:
        result = source_service.scan_source(ctx, args.source, trigger="cli")
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    else:
        result = source_service.scan_all(ctx, trigger="cli")
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def _cmd_tailor(ctx, args: argparse.Namespace) -> int:
    job_id = args.job
    if args.job.startswith(("http://", "https://")):
        imported = source_service.import_url(ctx, args.job)
        job_id = str(imported["job_id"])
    kinds = ["cv", "cover_letter"] if args.kind == "both" else [args.kind]
    result = tailoring.generate(ctx, job_id, kinds=kinds)
    for doc in result["documents"]:
        print(f"{doc['id']}  {doc['kind']}  {doc['title']}  claims={len(doc.get('claims', []))}")
        print(f"  diff: {doc.get('diff', {}).get('summary', '')}")
    print("Draft created. Request/approve export in the web UI, or inspect with `scout agent`.")
    return 0


def _cmd_status(ctx, args: argparse.Namespace) -> int:
    service = AgentService(ctx)
    data = service.today()
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        return 0
    print(f"Scout {__version__} Â· {data['date']}")
    print(f"Agent coverage: {data['coverage']['percent']}% ({data['coverage']['agentic']}/{data['coverage']['total']} journeys)")
    print(f"Active missions: {len([m for m in data['missions'] if m['status'] == 'active'])}")
    print(f"Pending approvals: {len(data['approvals'])}")
    print(f"Due follow-ups: {len(data['followups'])}")
    for mission in data["missions"][:5]:
        print(f"  {mission['status']:<9} {mission['title']}")
    return 0


def _cmd_export(ctx, args: argparse.Namespace) -> int:
    destination = Path(args.dir).expanduser() if args.dir else ctx.settings.exports_dir / f"scout-export-{__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(export_payload(ctx), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(str(destination))
    return 0


def _cmd_approvals(ctx, args: argparse.Namespace) -> int:
    if args.approval_command == "list":
        for approval in ctx.approvals.list(limit=50):
            print(f"{approval['id']}  {approval['status']:<9} {approval['kind']:<18} {approval['title']}")
        return 0
    if args.approval_command == "approve":
        approval = approval_service.decide(ctx, args.approval_id, "approve", args.note, actor="cli-user")
        print(json.dumps(approval, indent=2, ensure_ascii=False, default=str))
        return 0
    if args.approval_command == "reject":
        approval = approval_service.decide(ctx, args.approval_id, "reject", args.note, actor="cli-user")
        print(json.dumps(approval, indent=2, ensure_ascii=False, default=str))
        return 0
    if args.approval_command == "execute":
        result = approval_service.execute(ctx, args.approval_id, confirm=True)
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        return 0
    return 2


def _cmd_backup(ctx, args: argparse.Namespace) -> int:
    destination = Path(args.dir).expanduser() if args.dir else ctx.settings.backups_dir / f"scout-{__import__('datetime').datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    ctx.db.backup(destination)
    print(str(destination))
    return 0


def _print_trace(ctx, run_id: str) -> None:
    detail = ctx.agent.detail(run_id)
    for tool in detail.get("tool_calls", []):
        print(f"  tool {tool.get('tool_name')} Â· {tool.get('status')}")
    for interrupt in detail.get("interrupts", []):
        if interrupt.get("status") == "open":
            print(f"  paused: {interrupt.get('id')} ({interrupt.get('kind')})")


if __name__ == "__main__":
    raise SystemExit(main())


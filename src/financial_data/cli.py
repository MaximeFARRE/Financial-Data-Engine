"""Small command line entry point for local operations."""

import argparse
import json

from . import health, indicator_help, init, metadata, register_catalog, search_catalog, status, sync
from .database import database_path


def main():
    parser = argparse.ArgumentParser(prog="financial-data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("status")
    commands.add_parser("health", help="Show series health, staleness and quality issues")
    reference = commands.add_parser("indicators", help="Show indicator signatures and formulas as JSON")
    reference.add_argument("name", nargs="?", help="Public function name (omit to list all)")
    setup = commands.add_parser("setup", help="Initialize if needed, register selected catalog IDs and sync")
    setup.add_argument("series", nargs="+", help="Explicit catalog series IDs")
    run = commands.add_parser("sync", help="Refresh registered series")
    run.add_argument("series", nargs="*", help="Series IDs (omit to refresh all)")
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Read the available history")
    mode.add_argument("--due", action="store_true", help="Refresh only series due for a check")
    args = parser.parse_args()
    if args.command == "init":
        print(init())
    elif args.command == "setup":
        selected = args.series
        available = set(search_catalog()["series_id"])
        if len(selected) != len(set(selected)) or any(sid not in available for sid in selected):
            setup.error("provide distinct, exact catalog series IDs")
        if not database_path().is_file():
            init()
        ready, results = [], []
        for sid in selected:
            try:
                if sid == "EUR_OVERNIGHT_EONIA_ESTR":
                    register_catalog(sid)
                else:
                    try:
                        metadata(sid)
                    except KeyError:
                        register_catalog(sid)
                ready.append(sid)
            except Exception as error:
                results.append({"series_id": sid, "status": "error", "error": str(error)})
        if ready:
            results.extend(sync(ready))
        print(json.dumps(results, ensure_ascii=False, indent=2, default=str))
        return int(any(row["status"] == "error" for row in results))
    elif args.command == "status":
        print(status().to_string(index=False))
    elif args.command == "health":
        print(health().to_string(index=False))
    elif args.command == "indicators":
        try:
            result = indicator_help(args.name)
        except KeyError as error:
            reference.error(error.args[0])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        try:
            result = sync(args.series or None, full=args.full, due_only=args.due)
        except (RuntimeError, FileNotFoundError) as error:
            parser.exit(1, f"financial-data sync: {error}\n")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if any(row["status"] == "error" for row in result):
            return 1
    return 0

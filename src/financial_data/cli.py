"""Small command line entry point for local operations."""

import argparse
import json

from . import health, indicator_help, init, status, sync


def main():
    parser = argparse.ArgumentParser(prog="financial-data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("status")
    commands.add_parser("health", help="Show series health, staleness and quality issues")
    reference = commands.add_parser("indicators", help="Show indicator signatures and formulas as JSON")
    reference.add_argument("name", nargs="?", help="Public function name (omit to list all)")
    run = commands.add_parser("sync", help="Refresh registered series")
    run.add_argument("series", nargs="*", help="Series IDs (omit to refresh all)")
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Read the available history")
    mode.add_argument("--due", action="store_true", help="Refresh only series due for a check")
    args = parser.parse_args()
    if args.command == "init":
        print(init())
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

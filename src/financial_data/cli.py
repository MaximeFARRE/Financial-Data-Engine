"""Small command line entry point for local operations."""

import argparse
import json

from . import indicator_help, init, status, sync


def main():
    parser = argparse.ArgumentParser(prog="financial-data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("status")
    reference = commands.add_parser("indicators", help="Show indicator signatures and formulas as JSON")
    reference.add_argument("name", nargs="?", help="Public function name (omit to list all)")
    run = commands.add_parser("sync")
    run.add_argument("series", nargs="+")
    run.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if args.command == "init":
        print(init())
    elif args.command == "status":
        print(status().to_string(index=False))
    elif args.command == "indicators":
        try:
            result = indicator_help(args.name)
        except KeyError as error:
            reference.error(error.args[0])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        result = sync(args.series, full=args.full)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if any(row["status"] == "error" for row in result):
            return 1
    return 0

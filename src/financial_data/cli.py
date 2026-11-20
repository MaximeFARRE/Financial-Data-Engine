"""Small command line entry point for local operations."""

import argparse
import json

from . import init, status, sync


def main():
    parser = argparse.ArgumentParser(prog="financial-data")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("status")
    run = commands.add_parser("sync")
    run.add_argument("series", nargs="+")
    run.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if args.command == "init":
        print(init())
    elif args.command == "status":
        print(status().to_string(index=False))
    else:
        result = sync(args.series, full=args.full)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if any(row["status"] == "error" for row in result):
            return 1
    return 0

from __future__ import annotations

import argparse
import sys

import uvicorn

from florian.config import Settings
from florian.runtime.doctor import config_report, doctor_report, dumps_pretty


def _cmd_start(args: argparse.Namespace) -> int:
    uvicorn.run("florian.main:app", host=args.host, port=args.port, reload=False)
    return 0


def _cmd_doctor(_: argparse.Namespace) -> int:
    settings = Settings.from_env()
    settings.ensure_runtime_dirs()
    print(dumps_pretty(doctor_report(settings)))
    return 0


def _cmd_config_show(_: argparse.Namespace) -> int:
    settings = Settings.from_env()
    print(dumps_pretty(config_report(settings)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="florian")
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start", help="Start API server")
    start.add_argument("--host", default="127.0.0.1")
    start.add_argument("--port", type=int, default=8000)
    start.set_defaults(func=_cmd_start)

    doctor = sub.add_parser("doctor", help="Run runtime diagnostics")
    doctor.set_defaults(func=_cmd_doctor)

    config = sub.add_parser("config", help="Configuration commands")
    config_sub = config.add_subparsers(dest="config_cmd", required=True)
    config_show = config_sub.add_parser("show", help="Show resolved configuration")
    config_show.set_defaults(func=_cmd_config_show)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

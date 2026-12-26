"""Console entry point for the EMPIRE local web application."""

from __future__ import annotations

import argparse
import ipaddress
import logging
import os

import uvicorn


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="empire-web",
        description="Run the local EMPIRE scenario management and route-planning app.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: loopback only)")
    parser.add_argument("--port", type=int, default=8000, help="TCP port (default: 8000)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 1 <= args.port <= 65535:
        raise SystemExit("--port must be between 1 and 65535")

    try:
        loopback = ipaddress.ip_address(args.host).is_loopback
    except ValueError:
        loopback = args.host.lower() == "localhost"
    if not loopback and not os.getenv("EMPIRE_API_TOKEN"):
        logging.warning(
            "Binding to a non-loopback interface without EMPIRE_API_TOKEN. "
            "Use a strong bearer token and a TLS-terminating reverse proxy for remote access."
        )

    uvicorn.run(
        "empire.api:app",
        host=args.host,
        port=args.port,
        proxy_headers=False,
        server_header=False,
        reload=False,
        access_log=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

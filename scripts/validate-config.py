#!/usr/bin/env python3
"""Validate config/*.yaml + .env and print actionable errors."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from config_engine import (
    ConfigValidationError,
    load_config_bundle,
    to_pretty_json,
    validate_and_normalize,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate homelab config")
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Path to config directory (default: config)",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to env file relative to repo root (default: .env)",
    )
    parser.add_argument(
        "--print-normalized",
        action="store_true",
        help="Print normalized config JSON when validation succeeds",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]

    try:
        config, env_values = load_config_bundle(
            repo_root,
            config_dir=args.config_dir,
            env_file=args.env_file,
        )
        normalized = validate_and_normalize(config, env_values)
    except (FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    except ConfigValidationError as err:
        print(err.format_message(), file=sys.stderr)
        return 1

    print("Configuration validation succeeded.")
    if args.print_normalized:
        print(to_pretty_json(normalized))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

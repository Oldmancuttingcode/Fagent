"""Command line entry point for Fashion Radar collection."""

from __future__ import annotations

import argparse

from app.services.pipeline_runner import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect and process fashion news.")
    parser.add_argument("--hours", type=int, default=None, help="Recent article window in hours.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum articles to process.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    result = run_pipeline(hours=args.hours, limit=args.limit)
    print(
        "Pipeline complete: "
        f"collected={result.collected}, saved={result.saved}, "
        f"skipped={result.skipped}, failed={result.failed}"
    )


if __name__ == "__main__":
    main()

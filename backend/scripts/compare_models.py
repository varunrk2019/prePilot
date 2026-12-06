"""Compare models on the same interview questions and write a report you can read.

    cd backend && .venv/bin/python scripts/compare_models.py                 # every configured provider
    .venv/bin/python scripts/compare_models.py --judge claude_cli:sonnet     # blind reviewer model
    .venv/bin/python scripts/compare_models.py --models gemini:gemini-3.8-flash,claude_cli:haiku
    .venv/bin/python scripts/compare_models.py --all --repeats 2 --include-opus

Candidates default to every provider you have set up (Gemini key, Anthropic key, `claude` CLI), each
with its fast and strong model. A quick subset of questions runs by default (use --all for all 39).
`claude_cli` models spend your Claude subscription allowance; the script tells you roughly how many
requests it will make and asks before starting. Output: compare-output/report.md (summary,
recommendation, answers side by side) and results.json. Keys are never printed.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import shutil
import sys
from pathlib import Path

from app.comparekit import (
    Candidate,
    build_candidate,
    default_specs,
    recommend,
    render_markdown,
    run_comparison,
    summarise,
    to_json,
)
from app.config import ConfigError, Settings
from app.evalcases import CASES, quick_subset


def pick_judge(cfg: Settings, specs: list[str], wanted: str | None) -> str | None:
    if wanted == "none":
        return None
    if wanted:
        return wanted
    # Prefer a strong Claude model as the reviewer; it must not be a stand-in for the models under test.
    for spec in specs:
        if spec == f"anthropic:{cfg.llm_model_strong}" or spec == f"claude_cli:{cfg.claude_cli_model_strong}":
            return spec
    return next((s for s in specs if s.startswith("gemini:") and cfg.gemini_model_strong in s), None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", help="comma-separated provider:model list (default: all configured)")
    ap.add_argument("--judge", help="provider:model for the blind reviewer, or 'none' (default: auto)")
    ap.add_argument("--all", action="store_true", help="all 39 questions instead of a 14-question subset")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--include-opus", action="store_true")
    ap.add_argument("--live-budget", type=float, default=4.0, help="max p90 first-word seconds for 'live' pick")
    ap.add_argument("--pace", type=float, default=0.5, help="seconds between requests (most providers)")
    ap.add_argument("--gemini-pace", type=float, default=7.0,
                    help="seconds between Gemini requests (the free tier allows only a few per minute)")
    ap.add_argument("--out", default="compare-output")
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    a = ap.parse_args()

    logging.getLogger("preppilot.llm").setLevel(logging.CRITICAL)  # failures are summarised in the report
    cfg = Settings()
    specs = [s.strip() for s in a.models.split(",")] if a.models else default_specs(
        cfg, cli_available=bool(shutil.which(cfg.claude_cli_path)), include_opus=a.include_opus)
    if not specs:
        print("No providers configured. Add GEMINI_API_KEY and/or ANTHROPIC_API_KEY to .env, or install Claude Code.")
        return 1
    judge_spec = pick_judge(cfg, specs, a.judge)
    cases = CASES if a.all else quick_subset(CASES, 14)

    n_gen = len(specs) * len(cases) * a.repeats
    n_judge = n_gen if judge_spec else 0
    print(f"Models ({len(specs)}): {', '.join(specs)}")
    print(f"Reviewer: {judge_spec or 'none (rule checks only)'}")
    print(f"Questions: {len(cases)} x {a.repeats} run(s) -> about {n_gen} answer requests + {n_judge} review requests")
    gem = sum(1 for s in specs if s.startswith("gemini")) * len(cases) * a.repeats
    if gem:
        print(f"NOTE: Gemini requests are spaced {a.gemini_pace:.0f}s apart to respect the free tier: about "
              f"{gem * a.gemini_pace / 60:.0f} minutes for the Gemini models alone.")
    cli_calls = sum(1 for s in specs if s.startswith("claude_cli")) * len(cases) * a.repeats
    if judge_spec and judge_spec.startswith("claude_cli"):
        cli_calls += n_judge
    if cli_calls:
        print(f"NOTE: about {cli_calls} requests go through your Claude subscription and count toward its usage limits.")
    if not a.yes:
        if not sys.stdin.isatty():
            print("Not interactive: pass --yes to start.")
            return 1
        if input("Start? [y/N] ").strip().lower() != "y":
            return 0

    try:
        candidates: list[Candidate] = [build_candidate(cfg, s) for s in specs]
        judge = build_candidate(cfg, judge_spec) if judge_spec else None
    except (ConfigError, ValueError) as exc:
        print(f"Cannot start: {exc}")
        return 1

    done = {"n": 0}

    def progress(msg: str) -> None:
        done["n"] += 1
        if done["n"] % 5 == 0:
            print(f"  {done['n']}/{n_gen} answers ({msg})", flush=True)

    samples = asyncio.run(run_comparison(candidates, cases, repeats=a.repeats, judge=judge,
                                         pace_s={"default": a.pace, "gemini": a.gemini_pace}, on_progress=progress))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(render_markdown(samples, cases, a.live_budget), encoding="utf-8")
    (out / "results.json").write_text(to_json(samples), encoding="utf-8")

    print(f"\n{'model':<34}{'quality':>8}{'rules':>7}{'clean':>7}{'1st word':>10}{'total':>8}  fails")
    for s in summarise(samples):
        ft = f"{s.ttft_median:.1f}s" if s.ttft_median is not None else "-"
        tt = f"{s.total_median:.1f}s" if s.total_median is not None else "-"
        print(f"{s.name:<34}{s.quality:>8.0%}{s.rule_rate:>7.0%}{s.clean_rate:>7.0%}{ft:>10}{tt:>8}  {s.failures}/{s.samples}")
    rec = recommend(summarise(samples), a.live_budget)
    print("\nBest quality:", rec.get("best_quality"))
    print("Best for live:", rec.get("best_for_live", "none met the speed budget"))
    print(f"\nFull report with every answer side by side: {out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

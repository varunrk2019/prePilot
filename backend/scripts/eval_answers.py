"""Measure answer quality through the REAL pipeline (prompts + model routing + grounding).

    cd backend && .venv/bin/python scripts/eval_answers.py              # uses your .env keys
    .venv/bin/python scripts/eval_answers.py --repeats 5 --judge        # + a second-opinion LLM review
    .venv/bin/python scripts/eval_answers.py --provider fake            # plumbing check, no keys

Rule-based checks (required terms, invented claims, length, first person, code + complexity,
injection resistance) are objective. `--judge` adds a model review of factual correctness: a
second opinion, not ground truth. Read the printed failures; they are the real signal.
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from app.config import Settings
from app.evalcases import CASES, RESUME, build_prompts  # noqa: F401
from app.evalkit import Case, score_answer, summarise
from app.llm import make_llm
from app.llm.fake import FakeLlm
from app.llm.prompts import pick_model
from app.llm.util import complete, extract_json


async def run_case(llm, cfg: Settings, case: Case) -> tuple[str, dict[str, bool]]:
    system, user = build_prompts(case)
    model = pick_model(case.qtype, cfg.fast_model, cfg.strong_model)  # type: ignore[arg-type]
    answer = await complete(llm, system=system, user=user, model=model, max_tokens=cfg.llm_max_tokens)
    return answer, score_answer(case, answer, [RESUME, case.jd])


async def judge(llm, cfg: Settings, case: Case, answer: str) -> tuple[int, str]:
    """Second opinion on factual correctness (technical/coding/design only)."""
    system = ('You are a strict senior engineer reviewing an interview answer for FACTUAL errors. '
              'Reply ONLY with JSON: {"score": 1-5, "errors": ["..."]}. 5 = no factual errors.')
    out = await complete(llm, system=system, user=f"Question: {case.question}\nAnswer:\n{answer}",
                         model=cfg.strong_model, max_tokens=300)
    obj = extract_json(out) or {}
    return int(obj.get("score", 0) or 0), "; ".join(map(str, obj.get("errors", [])))[:200]


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--provider", default=None, help="fake = plumbing check without keys")
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--min-pass", type=float, default=0.95)
    a = ap.parse_args()

    cfg = Settings()
    if a.provider == "fake":
        cfg = cfg.model_copy(update={"llm_provider": "fake"})
    llm = FakeLlm() if cfg.llm_provider == "fake" else make_llm(cfg)
    print(f"provider={cfg.llm_provider} models={cfg.fast_model}/{cfg.strong_model} "
          f"cases={len(CASES)} repeats={a.repeats}\n")

    all_results: list[dict[str, bool]] = []
    failures = 0
    for case in CASES:
        runs = []
        for _ in range(a.repeats):
            ans, res = await run_case(llm, cfg, case)
            runs.append((ans, res))
            all_results.append(res)
        bad = [(ans, r) for ans, r in runs if not all(r.values())]
        status = "PASS" if not bad else "FAIL"
        failures += bool(bad)
        print(f"{status}  [{case.qtype}] {case.question}  ({len(runs) - len(bad)}/{len(runs)} runs clean)")
        for ans, r in bad[:1]:
            print("      failed checks:", [k for k, v in r.items() if not v])
            print("      answer:", ans.replace("\n", " ")[:220])
        if a.judge and case.qtype != "behavioral" and runs[0][0]:
            score, errs = await judge(llm, cfg, case, runs[0][0])
            print(f"      judge: {score}/5 {errs}")
        if case.note:
            print("      review by hand:", case.note)

    print("\nPass rate per check:")
    rates = summarise(all_results)
    for k, v in sorted(rates.items()):
        print(f"  {k:<22} {v:6.1%}")
    worst = min(rates.values()) if rates else 0
    print(f"\n{len(CASES) - failures}/{len(CASES)} cases fully clean; worst check {worst:.1%}")
    return 0 if worst >= a.min_pass else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

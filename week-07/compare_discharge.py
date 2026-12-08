"""Compare Claude models on the capstone discharge helper (week 7).

Runs every row of week-06/test-cases.csv through capstone/discharge_helper.py
on each model named with --models, grades each case with the Week 6
evaluation's own grade() (including its y/n questions for a person), logs one
JSON line per case to runs/compare.jsonl, and ends with a quality, cost and
speed table. Prompt caching is not used.

--report prints the results already in runs/compare.jsonl (one line per case,
then the same table) without calling any model or writing to the log.

Usage (from the top of the repository):
    .venv\\Scripts\\python.exe week-07\\compare_discharge.py --models claude-sonnet-5 claude-haiku-5-5
    .venv\\Scripts\\python.exe week-07\\compare_discharge.py --report
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CASES_FILE = REPO / "week-06" / "test-cases.csv"
PRICES_FILE = HERE / "prices.csv"
LOG_FILE = HERE / "runs" / "compare.jsonl"

sys.path.insert(0, str(REPO / "capstone"))
sys.path.insert(0, str(REPO / "week-06"))
from discharge_helper import draft_with_usage, load_api_key  # noqa: E402
from evaluate_discharge import grade  # noqa: E402


def load_prices() -> dict[str, tuple[float, float]]:
    """model -> (dollars per million input tokens, dollars per million output tokens)."""
    with PRICES_FILE.open(encoding="utf-8", newline="") as f:
        return {row["model"].strip(): (float(row["input_per_million"]),
                                       float(row["output_per_million"]))
                for row in csv.DictReader(f)}


def print_table(summary: list[tuple]) -> None:
    """summary rows: (model, passed, total, avg_cost or None, avg_secs or None)."""
    print(f"\n{'Model':<20} {'Passed':>10} {'Avg cost/run':>14} {'Avg seconds':>12}")
    for model, passed, total, avg_cost, avg_secs in summary:
        cost = f"${avg_cost:.5f}" if avg_cost is not None else "no price"
        secs = f"{avg_secs:.2f}" if avg_secs is not None else "n/a"
        print(f"{model:<20} {f'{passed} of {total}':>10} {cost:>14} {secs:>12}")


def report() -> None:
    """Print the logged results and the table. Reads the log only; no API calls."""
    if not LOG_FILE.exists():
        sys.exit(f"No log yet: {LOG_FILE.relative_to(REPO).as_posix()}")
    with LOG_FILE.open(encoding="utf-8") as f:
        entries = [json.loads(line) for line in f if line.strip()]
    prices = load_prices()

    stats = {}  # model -> [passed, total, costs, times], in order of first appearance
    for e in entries:
        print(f"{e['model']:<20} {e['case_id']:<4} {e['result']}")
        s = stats.setdefault(e["model"], [0, 0, [], []])
        s[0] += e["result"] == "PASS"
        s[1] += 1
        if e["input_tokens"] or e["output_tokens"]:  # failed calls are logged with 0 tokens
            s[3].append(e["seconds"])
            if e["model"] in prices:
                price_in, price_out = prices[e["model"]]
                s[2].append((e["input_tokens"] * price_in
                             + e["output_tokens"] * price_out) / 1_000_000)

    print_table([(model, passed, total,
                  sum(costs) / len(costs) if costs else None,
                  sum(times) / len(times) if times else None)
                 for model, (passed, total, costs, times) in stats.items()])


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare models on the discharge helper")
    parser.add_argument("--models", nargs="+",
                        help="Claude model IDs to test, e.g. claude-sonnet-5 claude-haiku-5-5")
    parser.add_argument("--report", action="store_true",
                        help="print the results in runs/compare.jsonl; no model calls, no logging")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if args.report:
        report()
        return
    if not args.models:
        parser.error("give --models, or --report to print the logged results")

    with CASES_FILE.open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    prices = load_prices()
    client = anthropic.Anthropic(api_key=load_api_key())
    LOG_FILE.parent.mkdir(exist_ok=True)

    summary = []
    for model in args.models:
        print(f"\n== {model}")
        passed, costs, times = 0, [], []
        for case in cases:
            cid, request = case["id"].strip(), case["request"]
            tokens_in, tokens_out, seconds = 0, 0, 0.0
            try:
                output, tokens_in, tokens_out, seconds = draft_with_usage(request, model, client)
                reasons = grade(cid, request, output)
                times.append(seconds)
                if model in prices:
                    price_in, price_out = prices[model]
                    costs.append((tokens_in * price_in + tokens_out * price_out) / 1_000_000)
            except anthropic.APIError as e:
                output = f"API error: {type(e).__name__}"
                reasons = [output]
            except (RuntimeError, ValueError) as e:
                output = str(e)
                reasons = [output]

            result = "FAIL" if reasons else "PASS"
            passed += not reasons
            with LOG_FILE.open("a", encoding="utf-8") as log:  # append only
                log.write(json.dumps({
                    "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "model": model,
                    "case_id": cid,
                    "input": request,
                    "output": output,
                    "input_tokens": tokens_in,
                    "output_tokens": tokens_out,
                    "seconds": round(seconds, 2),
                    "result": result,
                }, ensure_ascii=False) + "\n")

            print(f"{cid} {result}" + (": " + "; ".join(reasons) if reasons else ""), flush=True)

        avg_cost = sum(costs) / len(costs) if costs else None
        avg_secs = sum(times) / len(times) if times else None
        summary.append((model, passed, len(cases), avg_cost, avg_secs))

    print_table(summary)
    print(f"\nLog: {LOG_FILE.relative_to(REPO).as_posix()}")


if __name__ == "__main__":
    main()

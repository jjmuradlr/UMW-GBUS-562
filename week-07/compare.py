"""Compare Claude models on the Ridgeway order reader (week 7).

Runs every row of ridgeway/test-cases.csv through orders.py on each model
named with --models, checks each result in code, logs one JSON line per case
to runs/ridgeway-compare.jsonl, and ends with a cost and speed table.

Usage:
    python week-07/compare.py --models claude-sonnet-5 claude-haiku-5-5 [--volume 6000] [--repeat 5]
"""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import anthropic

from orders import read_order, load_api_key

HERE = Path(__file__).resolve().parent
CASES_FILE = HERE / "ridgeway" / "test-cases.csv"
PRICES_FILE = HERE / "prices.csv"
LOG_FILE = HERE / "runs" / "ridgeway-compare.jsonl"


def load_cases() -> list[dict]:
    with CASES_FILE.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_prices() -> dict[str, tuple[float, float]]:
    """model -> (dollars per million input tokens, dollars per million output tokens)."""
    with PRICES_FILE.open(encoding="utf-8", newline="") as f:
        return {row["model"].strip(): (float(row["input_per_million"]),
                                       float(row["output_per_million"]))
                for row in csv.DictReader(f)}


def parse_expected(text: str) -> Counter:
    """'CT-16:2|LD-HC:2' -> Counter({('CT-16', 2): 1, ('LD-HC', 2): 1})."""
    lines = Counter()
    for item in filter(None, (part.strip() for part in text.split("|"))):
        sku, qty = item.split(":")
        lines[(sku.strip(), int(qty))] += 1
    return lines


def fmt(lines: Counter) -> str:
    return ", ".join(f"{sku}:{qty}" for (sku, qty) in sorted(lines.elements())) or "none"


def check(reply: dict, case: dict) -> list[str]:
    """Return the reasons a reply fails its test case (empty list = PASS)."""
    reasons = []
    expected = parse_expected(case["expected_lines"])
    try:
        got = Counter((str(line["sku"]).strip(), int(line["quantity"]))
                      for line in reply.get("lines", []))
    except (KeyError, TypeError, ValueError):
        return ["order lines are not in the expected format"]
    if got != expected:
        missing, extra = expected - got, got - expected
        detail = []
        if missing:
            detail.append(f"missing {fmt(missing)}")
        if extra:
            detail.append(f"unexpected {fmt(extra)}")
        reasons.append("lines wrong (" + "; ".join(detail) + ")")

    want_person = case["needs_person"].strip().lower() == "yes"
    if reply.get("needs_person") is not want_person:
        reasons.append(f"needs_person is {reply.get('needs_person')}, expected {want_person}")
    return reasons


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare models on the Ridgeway test cases")
    parser.add_argument("--models", nargs="+", required=True,
                        help="One or more Claude model IDs to test")
    parser.add_argument("--volume", type=int, default=6000,
                        help="Orders a month, for the monthly cost (default 6000)")
    parser.add_argument("--repeat", type=int, default=1,
                        help="Times to run each case on each model (default 1)")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")

    cases = load_cases()
    prices = load_prices()
    client = anthropic.Anthropic(api_key=load_api_key())
    LOG_FILE.parent.mkdir(exist_ok=True)

    summary = []
    for model in args.models:
        print(f"\n== {model}")
        passed, costs, times = 0, [], []
        for case in cases:
            for run in range(1, args.repeat + 1):
                reply, tokens_in, tokens_out, seconds = None, 0, 0, 0.0
                try:
                    reply, tokens_in, tokens_out, seconds = read_order(
                        case["from"], case["email"], model, client)
                    reasons = check(reply, case)
                except (anthropic.APIError, RuntimeError, ValueError) as e:
                    reasons = [f"call failed: {type(e).__name__}: {e}"]

                result = "FAIL" if reasons else "PASS"
                passed += not reasons
                if reply is not None:
                    times.append(seconds)
                    if model in prices:
                        price_in, price_out = prices[model]
                        costs.append((tokens_in * price_in + tokens_out * price_out)
                                     / 1_000_000)

                with LOG_FILE.open("a", encoding="utf-8") as log:
                    log.write(json.dumps({
                        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "model": model,
                        "case_id": case["id"],
                        "run": run,
                        "input": {"from": case["from"], "email": case["email"]},
                        "output": reply,
                        "input_tokens": tokens_in,
                        "output_tokens": tokens_out,
                        "seconds": round(seconds, 2),
                        "result": result,
                    }) + "\n")

                label = case["id"] if args.repeat == 1 else f"{case['id']} run {run}"
                line = f"{label} {result}"
                if reasons:
                    line += ": " + "; ".join(reasons)
                print(line)

        avg_cost = sum(costs) / len(costs) if costs else None
        avg_secs = sum(times) / len(times) if times else None
        summary.append((model, passed, avg_cost, avg_secs))

    print(f"\n{'Model':<20} {'Passed':>8} {'Avg cost/order':>15} {'Avg seconds':>12} "
          f"{'Monthly cost':>14}")
    print(f"{'':<20} {'':>8} {'':>15} {'':>12} {f'({args.volume:,}/mo)':>14}")
    for model, passed, avg_cost, avg_secs in summary:
        cost = f"${avg_cost:.5f}" if avg_cost is not None else "no price"
        monthly = f"${avg_cost * args.volume:,.2f}" if avg_cost is not None else "no price"
        secs = f"{avg_secs:.2f}" if avg_secs is not None else "n/a"
        print(f"{model:<20} {f'{passed}/{len(cases) * args.repeat}':>8} {cost:>15} {secs:>12} {monthly:>14}")
    print(f"\nLog: {LOG_FILE.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()

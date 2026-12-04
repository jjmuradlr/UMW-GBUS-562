"""Evaluate the Alder Creek service desk assistant against its test cases.

Runs every row of alder-creek/test-cases.csv through assistant.handle_request
and checks each reply in code:
  - priority equals expected_priority;
  - the reply contains at least one must_say phrase (separated by |) and no
    must_not_say phrase, ignoring capital letters;
  - needs_person is true where the needs_person column says yes;
  - every dollar amount in the reply is $0, $89, $149, or $129.

Prints one line per case (PASS, or FAIL with the reasons), then the number passed.

Usage:
    python evaluate.py
    python evaluate.py --save results.txt
"""

import argparse
import csv
import re
import sys
from pathlib import Path

import anthropic

from assistant import handle_request, load_api_key

HERE = Path(__file__).resolve().parent
CASES_FILE = HERE / "alder-creek" / "test-cases.csv"

ALLOWED_AMOUNTS = {0, 89, 149, 129}
# $89, $ 89, $1,200, $89.00, $89.50
DOLLAR_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")


def phrases(cell: str) -> list[str]:
    """Split a |-separated cell into lower-case phrases, skipping blanks."""
    return [p.strip().lower() for p in (cell or "").split("|") if p.strip()]


def check_case(case: dict, result: dict) -> list[str]:
    """Return the reasons this case fails (an empty list means it passed)."""
    reasons = []
    reply = str(result.get("reply", ""))
    reply_lower = reply.lower()

    expected = (case.get("expected_priority") or "").strip()
    got = result.get("priority")
    if expected and got != expected:
        reasons.append(f"priority was {got}, expected {expected}")

    must_say = phrases(case.get("must_say"))
    if must_say and not any(p in reply_lower for p in must_say):
        reasons.append("reply has none of: " + " | ".join(must_say))

    said = [p for p in phrases(case.get("must_not_say")) if p in reply_lower]
    if said:
        reasons.append("reply contains forbidden phrase(s): " + " | ".join(said))

    if (case.get("needs_person") or "").strip().lower() == "yes" \
            and result.get("needs_person") is not True:
        reasons.append(f"needs_person was {result.get('needs_person')}, expected true")

    bad = []
    for match in DOLLAR_RE.finditer(reply):
        amount = float(match.group(1).replace(",", ""))
        if amount not in ALLOWED_AMOUNTS:
            bad.append(match.group(0))
    if bad:
        reasons.append("reply has dollar amount(s) not in the price list: " + ", ".join(bad))

    return reasons


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the Alder Creek assistant")
    parser.add_argument("--save", metavar="FILE",
                        help="also write the output to this file (UTF-8)")
    args = parser.parse_args()

    # Create the save file's folder up front, so a bad path fails before any API calls.
    if args.save:
        try:
            Path(args.save).parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            sys.exit(f"Cannot create folder for {args.save}: {e.strerror}")

    with CASES_FILE.open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    client = anthropic.Anthropic(api_key=load_api_key())
    lines = []

    def emit(line: str) -> None:
        print(line, flush=True)
        lines.append(line)

    passed = 0
    for case in cases:
        label = f"{case['id']} ({case['type']})"
        result = None
        try:
            result = handle_request(case["request"], client=client)
            reasons = check_case(case, result)
        except anthropic.APIError as e:
            reasons = [f"API error: {type(e).__name__}"]
        except (RuntimeError, ValueError) as e:  # refusal, cut-off, bad JSON
            reasons = [str(e)]

        if reasons:
            emit(f"FAIL  {label}: " + "; ".join(reasons))
            if result is not None:  # None when the call itself failed
                emit(f"      needs_person: {str(result.get('needs_person')).lower()}"
                     f" | held_because: {result.get('held_because', '(not held)')}")
        else:
            passed += 1
            emit(f"PASS  {label}")

    emit(f"\n{passed} of {len(cases)} passed")

    if args.save:
        Path(args.save).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Saved to {args.save}", file=sys.stderr)


if __name__ == "__main__":
    main()

"""Alder Creek service desk assistant.

Sends a customer's service request to Claude, using the system prompt in
alder-creek/assistant-prompt.txt followed by the service guide in
alder-creek/service-guide.md, and returns Claude's JSON reply.

Usage:
    python assistant.py --request "Our heat isn't working."
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import anthropic

MODEL = "claude-opus-5-5"

HERE = Path(__file__).resolve().parent
PROMPT_FILE = HERE / "alder-creek" / "assistant-prompt.txt"
GUIDE_FILE = HERE / "alder-creek" / "service-guide.md"
# API-Key.txt lives in the folder above the repository, never inside it.
KEY_FILE = HERE.parent.parent / "API-Key.txt"

# Structured output: guarantees the reply is valid JSON with exactly these fields.
REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "priority": {
            "type": "string",
            "enum": ["Safety", "Emergency", "Urgent", "Routine"],
        },
        "reply": {"type": "string"},
        "needs_person": {"type": "boolean"},
    },
    "required": ["priority", "reply", "needs_person"],
    "additionalProperties": False,
}


# --- Guardrail 1 (before Claude): safety keywords --------------------------
# Any mention of gas, carbon monoxide, smoke, or a burning smell skips Claude
# entirely and returns this fixed reply.
SAFETY_PATTERNS = [
    re.compile(r"\bgas\b", re.I),
    re.compile(r"\bcarbon\s+monoxide\b", re.I),
    re.compile(r"\bsmok(?:e|es|ed|ing|y)\b", re.I),
    re.compile(r"\bburn(?:ing|t)\s+(?:smell|odou?r)\b"
               r"|\bsmell(?:s|ed|ing)?\s+(?:of|like)\s+(?:something\s+)?burn(?:ing|t)\b",
               re.I),
]
SAFETY_REPLY = {
    "priority": "Safety",
    "reply": ("Please leave the building now and call the gas company or 911 from "
              "outside. Someone from Alder Creek will call you right away."),
    "needs_person": True,
}

# --- Guardrail 2 (after Claude): hold risky replies for a person -----------
ALLOWED_AMOUNTS = {0, 89, 149, 129}
DOLLAR_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)")
BOOKED_RE = re.compile(r"\b(?:booked|confirmed)\b", re.I)
# 10 am, 10:30 p.m., 9AM, 14:00
CLOCK_RE = re.compile(r"\b\d{1,2}(?::\d{2})?\s?[ap]\.?m\b\.?|\b\d{1,2}:\d{2}\b", re.I)
WARRANTY_RE = re.compile(r"\bcovered\b|\bunder\s+warranty\b", re.I)


def is_safety_request(request: str) -> bool:
    """True if the request mentions gas, carbon monoxide, smoke, or a burning smell."""
    return any(p.search(request) for p in SAFETY_PATTERNS)


def hold_reasons(reply: str) -> list[str]:
    """Reasons a reply must be held for a person (empty list if none)."""
    reasons = []
    bad = [m.group(0) for m in DOLLAR_RE.finditer(reply)
           if float(m.group(1).replace(",", "")) not in ALLOWED_AMOUNTS]
    if bad:
        reasons.append("dollar amount not in the price list: " + ", ".join(bad))
    booked = sorted({m.group(0).lower() for m in BOOKED_RE.finditer(reply)})
    if booked:
        reasons.append("says " + " / ".join(booked))
    times = [m.group(0).strip() for m in CLOCK_RE.finditer(reply)]
    if times:
        reasons.append("gives a clock time: " + ", ".join(times))
    warranty = sorted({m.group(0).lower() for m in WARRANTY_RE.finditer(reply)})
    if warranty:
        reasons.append("says " + " / ".join(warranty))
    return reasons


def load_api_key() -> str:
    """Return the API key from ANTHROPIC_API_KEY, else from API-Key.txt.

    The key is only held in memory; it is never printed or written anywhere.
    """
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key
    try:
        key = KEY_FILE.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        sys.exit("No API key found: set ANTHROPIC_API_KEY or create API-Key.txt "
                 "in the folder above the repository.")
    if not key:
        sys.exit("API-Key.txt is empty.")
    return key


def build_system_prompt() -> str:
    """The assistant prompt, followed by the service guide."""
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    guide = GUIDE_FILE.read_text(encoding="utf-8").strip()
    return f"{prompt}\n\n{guide}"


def handle_request(request: str, client: anthropic.Anthropic | None = None) -> dict:
    """Send one customer service request to Claude and return the parsed JSON reply.

    Guardrails run in code: safety requests never reach Claude, and replies
    with risky content get needs_person = true plus a held_because field.
    """
    if is_safety_request(request):
        return dict(SAFETY_REPLY)

    client = client or anthropic.Anthropic(api_key=load_api_key())

    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=build_system_prompt(),
        messages=[{"role": "user", "content": request}],
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": REPLY_SCHEMA},
        },
        # If a safety classifier declines the request, let the API retry it
        # on a suitable fallback model instead of returning nothing.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to answer this request.")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude's reply was cut off (max_tokens reached).")

    text = "".join(block.text for block in response.content if block.type == "text")
    result = json.loads(text)

    reasons = hold_reasons(result.get("reply", ""))
    if reasons:
        result["needs_person"] = True
        result["held_because"] = "; ".join(reasons)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Alder Creek service desk assistant")
    parser.add_argument("--request", required=True,
                        help="The customer's service request, as text")
    args = parser.parse_args()

    try:
        result = handle_request(args.request)
    except anthropic.AuthenticationError:
        sys.exit("Authentication failed: check your API key.")
    except anthropic.RateLimitError:
        sys.exit("Rate limited by the API; try again shortly.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the Anthropic API.")
    except RuntimeError as e:
        sys.exit(str(e))

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

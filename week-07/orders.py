"""Ridgeway Restaurant Supply order reader (week 7).

Sends a customer's email to Claude with the order-desk system prompt, the
catalog, and the standing orders, then prints Claude's JSON reply, the input
and output token counts, and how long the call took.

Usage:
    python week-07/orders.py --from orders@blueherondiner.example \
        --email "Just send our usual order. Thanks!" [--model claude-sonnet-5]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
DATA = HERE / "ridgeway"
PROMPT_FILE = DATA / "order-prompt.txt"
CATALOG_FILE = DATA / "catalog.csv"
STANDING_FILE = DATA / "standing-orders.csv"

# API-Key.txt lives in the folder above the repository, never inside it.
KEY_FILE = HERE.parent.parent / "API-Key.txt"

DEFAULT_MODEL = "claude-sonnet-5"

# Structured output: the reply is guaranteed to be JSON with exactly these fields.
ORDER_SCHEMA = {
    "type": "object",
    "properties": {
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sku": {"type": "string"},
                    "quantity": {"type": "integer"},
                },
                "required": ["sku", "quantity"],
                "additionalProperties": False,
            },
        },
        "needs_person": {"type": "boolean"},
        "note": {"type": "string"},
    },
    "required": ["lines", "needs_person", "note"],
    "additionalProperties": False,
}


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
    """The order prompt, followed by the catalog and the standing orders."""
    prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    catalog = CATALOG_FILE.read_text(encoding="utf-8").strip()
    standing = STANDING_FILE.read_text(encoding="utf-8").strip()
    return (f"{prompt}\n\n"
            f"Catalog (catalog.csv):\n{catalog}\n\n"
            f"Standing orders (standing-orders.csv):\n{standing}")


def read_order(sender: str, email: str, model: str = DEFAULT_MODEL,
               client: anthropic.Anthropic | None = None):
    """Send one order email to Claude.

    Returns (reply dict, input tokens, output tokens, seconds).
    """
    client = client or anthropic.Anthropic(api_key=load_api_key())

    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=16000,
        system=build_system_prompt(),
        messages=[{"role": "user", "content": f"From: {sender}\n\n{email}"}],
        output_config={"format": {"type": "json_schema", "schema": ORDER_SCHEMA}},
    )
    seconds = time.perf_counter() - start

    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to read this email.")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Claude's reply was cut off (max_tokens reached).")

    text = "".join(block.text for block in response.content if block.type == "text")
    reply = json.loads(text)
    return reply, response.usage.input_tokens, response.usage.output_tokens, seconds


def main() -> None:
    parser = argparse.ArgumentParser(description="Ridgeway order reader")
    parser.add_argument("--from", dest="sender", required=True,
                        help="The customer's email address")
    parser.add_argument("--email", required=True,
                        help="The text of the customer's email")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Claude model to use (default {DEFAULT_MODEL})")
    args = parser.parse_args()

    try:
        reply, tokens_in, tokens_out, seconds = read_order(
            args.sender, args.email, args.model)
    except anthropic.AuthenticationError:
        sys.exit("Error: the API key was rejected.")
    except anthropic.NotFoundError:
        sys.exit(f"Error: model '{args.model}' was not found.")
    except anthropic.RateLimitError:
        sys.exit("Error: rate limited; try again shortly.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Error: could not reach the Anthropic API.")
    except RuntimeError as e:
        sys.exit(f"Error: {e}")

    print(json.dumps(reply, indent=2))
    print(f"Input tokens:  {tokens_in}")
    print(f"Output tokens: {tokens_out}")
    print(f"Seconds:       {seconds:.2f}")


if __name__ == "__main__":
    main()

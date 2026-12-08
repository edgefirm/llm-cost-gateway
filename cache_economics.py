"""Prompt caching break-even from published prices. Pure arithmetic, no model calls.

Prices: Anthropic pricing page and OpenRouter models API, read 2026-12-06 (see prices.json).
Claude Sonnet 5.5: input $2.00, 5-minute cache write $2.50, cache read $0.10, per million tokens.
"""
import json
from pathlib import Path

P = json.loads((Path(__file__).parent / "prices.json").read_text())["models"]


def cost_uncached(model, prefix_tokens, calls):
    return calls * prefix_tokens * P[model]["in"] / 1e6


def cost_cached(model, prefix_tokens, calls):
    """One write, then reads, all inside the 5-minute window."""
    m = P[model]
    return (prefix_tokens * m["cache_write_5m"] + (calls - 1) * prefix_tokens * m["cache_read"]) / 1e6


if __name__ == "__main__":
    model, prefix = "anthropic/claude-sonnet-5.5", 20_000
    print(f"{model}, {prefix:,}-token prefix reused inside one 5-minute window")
    print("calls  uncached   cached  saving")
    for n in (1, 2, 3, 5, 20):
        a, b = cost_uncached(model, prefix, n), cost_cached(model, prefix, n)
        print(f"{n:>5}  ${a:>7.4f}  ${b:>7.4f}  {100 * (a - b) / a:>5.1f}%")
    month = 100_000
    print(f"{month:,} calls a month, best case, every call is a cache read:")
    print(f"  uncached ${cost_uncached(model, prefix, month):,.2f}   cached ${(month * prefix * P[model]['cache_read']) / 1e6:,.2f}")

"""Cost of a made-up monthly workload, all on the top model against routed by task. Prices from prices.json (2026-12-06).
The traffic mix and token counts are invented to show the method. They are not a client result."""
import json
from pathlib import Path

P = json.loads((Path(__file__).parent / "prices.json").read_text())["models"]

# task: (requests per month, input tokens, output tokens, routed model)
WORKLOAD = {
    "classify tickets": (700_000, 800, 50, "openai/gpt-6-luna"),
    "summarize threads": (250_000, 3_000, 300, "amazon/ergo-1.0"),
    "plan and reason": (50_000, 6_000, 1_500, "anthropic/claude-opus-5.5"),
}
TOP = "anthropic/claude-opus-5.5"


def monthly(model, n, tin, tout):
    m = P[model]
    return n * (tin * m["in"] + tout * m["out"]) / 1e6


all_top = routed = 0.0
print(f"{'task':<18}{'requests':>10}  {'all on top':>11}  {'routed':>9}  model")
for task, (n, tin, tout, model) in WORKLOAD.items():
    a, b = monthly(TOP, n, tin, tout), monthly(model, n, tin, tout)
    all_top += a
    routed += b
    print(f"{task:<18}{n:>10,}  ${a:>10,.2f}  ${b:>8,.2f}  {model}")
print(f"{'total':<18}{sum(w[0] for w in WORKLOAD.values()):>10,}  ${all_top:>10,.2f}  ${routed:>8,.2f}")
print(f"saving: {100 * (all_top - routed) / all_top:.1f}% of the all-top bill")

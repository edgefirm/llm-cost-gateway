"""Check a gateway config before it ships. Same idea as a policy file for an agent: the file is code, so test it."""
import json
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
PRICES = json.loads((HERE / "prices.json").read_text())


def check(cfg: dict, today: date, horizon_days: int = 45) -> list[str]:
    problems = []
    if cfg.get("default") != "deny":
        problems.append('default must be "deny" so an unlisted key or task is refused')
    for tier, models in cfg["tiers"].items():
        for m in models:
            if m not in PRICES["models"]:
                problems.append(f"{tier}: {m} has no price row, so spend cannot be counted")
            shutdown = PRICES["retired"].get(m)
            if shutdown:
                days = (date.fromisoformat(shutdown) - today).days
                if days <= horizon_days:
                    problems.append(f"{tier}: {m} shuts down on {shutdown} ({days} days away)")
    for task, tier in cfg["tasks"].items():
        if tier not in cfg["tiers"]:
            problems.append(f"task {task}: tier {tier} does not exist")
    for key, rule in cfg["keys"].items():
        if not rule.get("daily_cap_usd"):
            problems.append(f"key {key}: no daily dollar cap")
        if not rule.get("zdr_required"):
            problems.append(f"key {key}: zdr_required is off, so any endpoint that keeps data may serve it")
        if rule.get("pii") != "redact":
            problems.append(f"key {key}: pii must be redact")
        for tier in rule["tiers"]:
            if tier not in cfg["tiers"]:
                problems.append(f"key {key}: tier {tier} does not exist")
    return problems


if __name__ == "__main__":
    good = json.loads((HERE / "gateway_config.json").read_text())
    print("gateway_config.json on 2026-12-06:", check(good, date(2026, 12, 6)) or "valid")
    bad = json.loads((HERE / "gateway_config.json").read_text())
    bad["default"] = "allow"
    bad["tiers"]["mid"].append("openai/gpt-5")
    bad["keys"]["support-bot"]["daily_cap_usd"] = 0
    bad["keys"]["analyst-agent"]["zdr_required"] = False
    for p in check(bad, date(2026, 12, 6)):
        print("broken config ->", p)

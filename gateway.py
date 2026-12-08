"""A small LLM gateway: virtual keys, hard dollar caps, tier routing, fallback, cache, PII redaction, audit log.

The providers are stubs that echo a fixed reply, so this runs offline with no API key.
Token counts are word counts, which is a stand-in. Prices come from prices.json.
"""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
PRICES = json.loads((HERE / "prices.json").read_text())
CONFIG = json.loads((HERE / "gateway_config.json").read_text())

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
CARD = re.compile(r"\b(?:\d[ -]?){13,16}\b")


class Rejected(Exception):
    pass


class ProviderDown(Exception):
    pass


def tokens(text: str) -> int:
    return max(1, len(text.split()))


def price(model: str, tin: int, tout: int, cached: bool = False) -> float:
    p = PRICES["models"][model]
    rate_in = p["cache_read"] if cached else p["in"]
    return (tin * rate_in + tout * p["out"]) / 1_000_000


def redact(text: str) -> str:
    return CARD.sub("[card]", EMAIL.sub("[email]", text))


class Gateway:
    def __init__(self, config=CONFIG, today=None):
        self.cfg = config
        self.today = today or date(2026, 12, 6)
        self.down: set[str] = set()
        self.spent: dict[str, float] = {}
        self.cache: dict[str, str] = {}
        self.log: list[dict] = []

    def chain(self, tier: str) -> list[str]:
        """Models for a tier with retired ids removed."""
        live = []
        for m in self.cfg["tiers"][tier]:
            shutdown = PRICES["retired"].get(m)
            if shutdown and date.fromisoformat(shutdown) <= self.today:
                continue
            live.append(m)
        return live

    def complete(self, key: str, task: str, prompt: str, max_out: int = 200) -> dict:
        rule = self.cfg["keys"].get(key)
        if rule is None:
            raise Rejected(f"unknown key {key!r}: default deny")
        tier = self.cfg["tasks"].get(task)
        if tier is None or tier not in rule["tiers"]:
            raise Rejected(f"key {key!r} may not run task {task!r} on tier {tier!r}")
        safe = redact(prompt) if rule["pii"] == "redact" else prompt
        # The key is part of the cache key, so one team never reads another team's cached answer.
        digest = hashlib.sha256(f"{key}|{tier}|{safe}".encode()).hexdigest()[:12]
        if self.cfg["cache"]["enabled"] and digest in self.cache:
            self._record(key, "cache", 0, 0, 0.0, [], digest, True)
            return {"text": self.cache[digest], "model": "cache", "cost": 0.0}
        models = self.chain(tier)
        worst = price(models[0], tokens(safe), max_out)
        if self.spent.get(key, 0.0) + worst > rule["daily_cap_usd"]:
            raise Rejected(f"budget: {key!r} has ${self.spent.get(key, 0.0):.6f} of ${rule['daily_cap_usd']} and the next call may cost ${worst:.6f}")
        attempts = []
        for m in models:
            request = {"model": m, "prompt": safe, "provider": {"zdr": bool(rule["zdr_required"])}}
            try:
                text, tout = self._call(request)
            except ProviderDown:
                attempts.append(f"{m}: down")
                continue
            attempts.append(f"{m}: ok")
            cost = price(m, tokens(safe), tout)
            self.spent[key] = self.spent.get(key, 0.0) + cost
            self.cache[digest] = text
            self._record(key, m, tokens(safe), tout, cost, attempts, digest, False)
            return {"text": text, "model": m, "cost": cost, "request": request}
        raise Rejected(f"every model in tier {tier!r} failed: {attempts}")

    def _call(self, request: dict):
        if request["model"] in self.down:
            raise ProviderDown(request["model"])
        reply = f"[{request['model']}] ok"
        return reply, tokens(reply) * 4

    def _record(self, key, model, tin, tout, cost, attempts, digest, hit):
        # The log keeps a hash of the prompt, never the prompt itself.
        self.log.append({"key": key, "model": model, "tin": tin, "tout": tout, "cost": round(cost, 8), "attempts": attempts, "prompt_sha": digest, "cache_hit": hit})


def show(label, fn):
    try:
        r = fn()
        print(f"{label}: {r['model']} cost=${r['cost']:.8f}")
        return r
    except Rejected as e:
        print(f"{label}: REJECTED {e}")


if __name__ == "__main__":
    gw = Gateway()
    print("live small tier:", gw.chain("small"))
    gw_late = Gateway(today=date(2026, 12, 12))
    gw_late.cfg = {**CONFIG, "tiers": {**CONFIG["tiers"], "top": ["openai/gpt-5", "openai/gpt-6.2-sol"]}}
    print("top tier on 2026-12-12 with a stale gpt-5 id:", gw_late.chain("top"))

    r = show("1 classify", lambda: gw.complete("support-bot", "classify", "Is this ticket about billing or login? Customer ada@example.com says she was charged twice."))
    print("   sent to provider:", r["request"])
    show("2 same prompt again", lambda: gw.complete("support-bot", "classify", "Is this ticket about billing or login? Customer ada@example.com says she was charged twice."))
    show("3 support-bot asks for top tier", lambda: gw.complete("support-bot", "reason", "Plan a refund policy."))
    show("4 unknown key", lambda: gw.complete("old-test-key", "classify", "hello"))

    gw.down.add("anthropic/claude-opus-5.5")
    r = show("5 reason, primary down", lambda: gw.complete("analyst-agent", "reason", "Compare two vendor contracts and list the risks in each clause."))
    print("   attempts:", gw.log[-1]["attempts"])

    print("6 spending until the cap stops support-bot")
    for i in range(1, 12):
        r = show(f"   call {i}", lambda: gw.complete("support-bot", "summarize", f"Summarize ticket number {i}: " + "the printer jams after a firmware update " * 60, max_out=200))
        if r is None:
            break
    print(f"   support-bot spent ${gw.spent['support-bot']:.6f} against a cap of ${CONFIG['keys']['support-bot']['daily_cap_usd']}")
    print("last log row:", json.dumps(gw.log[-1]))

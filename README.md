# LLM Cost Gateway — Spend Caps, Prompt Caching & Model Routing

Reference Python LLM gateway with per-key spend caps, prompt-cache economics, tiered model routing, failover, and config validation.

- **Interactive Web Calculator (Claude, GPT-6.2, Gemini, DeepSeek + PDF export):** [edgefirm.io/tools/llm-api-cost-calculator](https://www.edgefirm.io/tools/llm-api-cost-calculator)
- **Full Engineering Guide:** [LLM Gateway Guide: Spend Caps, Routing & Failover](https://www.edgefirm.io/guides/llm-gateway)
- **Cost Optimization Service:** [LLM Cost Optimization & Model Routing](https://www.edgefirm.io/services/llm-cost-optimization)

## Files

- `gateway.py` — HTTP gateway with spend caps, routing, and provider failover
- `cache_economics.py` — Prompt-cache savings calculator
- `routing_savings.py` — Tiered model routing cost comparison
- `config_check.py` — Validates `gateway_config.json` and `prices.json`

## Quick Start

```bash
python3 config_check.py
python3 cache_economics.py
python3 routing_savings.py
```

## License

MIT — [EdgeFirm](https://www.edgefirm.io)

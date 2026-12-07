# USD per million tokens pr 6/12-26
PRICES = {
    "claude-haiku-5-5": {
        "input_tokens": 0.10,
        "output_tokens": 0.50,
        "cache_creation_input_tokens": 0.125,
        "cache_read_input_tokens": 0.01,
    },
}

def cost_usd(usage: dict, model: str) -> float:
    prices = PRICES[model]
    return sum((usage.get(k) or 0) * price for k, price in prices.items()) / 1_000_000

import pytest

from opsagent.pricing import cost_usd

MODEL = "claude-haiku-5-5"
cases = [
    # 1. hver token-type for sig: 1 mio. tokens = prisen i tabellen
    ({"input_tokens": 1_000_000}, 0.10),
    ({"output_tokens": 1_000_000}, 0.50),
    ({"cache_creation_input_tokens": 1_000_000}, 0.125),
    ({"cache_read_input_tokens": 1_000_000}, 0.01),
    # 2. typerne lægges sammen: 0.10 + 0.50
    ({"input_tokens": 1_000_000, "output_tokens": 1_000_000}, 0.60),
    # 3. realistiske kald: 2000 * 0.10/1e6 + 300 * 0.50/1e6
    ({"input_tokens": 2_000, "output_tokens": 300}, 0.00035),
    # ... + 5000 * 0.01/1e6
    ({"input_tokens": 2_000, "output_tokens": 300, "cache_read_input_tokens": 5_000}, 0.0004),
    # 4. manglende data
    ({}, 0.0),
    ({"input_tokens": 1_000_000, "cache_read_input_tokens": None}, 0.10),
    # 5. ukendte nøgler ignoreres
    ({"input_tokens": 1_000_000, "seconds": 3.2}, 0.10),
]

@pytest.mark.parametrize("usage,pris",cases)
def test_cost(usage,pris):
    assert cost_usd(usage,MODEL) == pris

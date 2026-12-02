"""Generate case_001 inputs — late-interaction token embeddings.

Tokens are standard basis vectors, so every MaxSim value is exact and
hand-verifiable: two distinct tokens have cosine 0, a token with itself
has cosine 1. One token, `t_name_variant`, is built with cosine exactly
0.8 to `t_name` (it is 0.8·e₀ + 0.6·e₁₀) — a deliberate near-synonym
("Sary" for "Sarah") so the fixture also exercises late interaction's
soft per-token matching. The construction is fully deterministic.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIM = 16


def e(i):
    """The i-th standard basis vector in DIM dimensions."""
    v = [0.0] * DIM
    v[i] = 1.0
    return v


def blend(i, j, a, b):
    """a·eᵢ + b·eⱼ — a unit vector when a² + b² = 1; its cosine to eᵢ is a."""
    v = [0.0] * DIM
    v[i], v[j] = a, b
    return v


t = {
    "t_name": e(0), "t_place": e(1), "t_enslaver": e(2), "t_age": e(3),
    "u1": e(4), "u2": e(5), "u3": e(6), "u4": e(7),
    "t_name_variant": blend(0, 10, 0.8, 0.6),  # cosine 0.8 with t_name
}

query = [t["t_name"], t["t_place"], t["t_enslaver"], t["t_age"]]
docs = {
    "doc-exact":       [t["t_name"], t["t_place"], t["t_enslaver"], t["t_age"]],
    "doc-superset":    [t["t_name"], t["t_place"], t["t_enslaver"], t["t_age"],
                        t["u1"], t["u2"], t["u3"]],
    "doc-namevariant": [t["t_name_variant"], t["t_place"], t["t_enslaver"], t["t_age"]],
    "doc-partial":     [t["t_name"], t["t_enslaver"], t["u1"], t["u2"]],
    "doc-unrelated":   [t["u1"], t["u2"], t["u3"], t["u4"]],
}

(HERE / "records.json").write_text(json.dumps({"query": query, "docs": docs}))
print("wrote records.json: 1 query (4 tokens), 5 docs")

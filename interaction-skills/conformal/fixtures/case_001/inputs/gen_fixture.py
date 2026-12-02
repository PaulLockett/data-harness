"""Generate case_001 inputs — split-conformal calibration & test scores.

Conformal's marginal-coverage guarantee requires only exchangeability:
calibration and test scores are i.i.d. draws from one distribution, so it
holds. Scores here model absolute residuals (a half-normal): the
nonconformity score |y − ŷ| of a well-specified regressor. The seed is
fixed so the fixture is frozen — capture once, replay forever.

case_001: n=1000, alpha=0.1  →  k = ⌈1001 × 0.9⌉ = 901.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
rng = random.Random(20260522)


def draw(n):
    # |N(0,1)| — a half-normal, standing in for absolute residuals.
    return [abs(rng.gauss(0.0, 1.0)) for _ in range(n)]


(HERE / "calibration.json").write_text(json.dumps(draw(1000)))
(HERE / "test.json").write_text(json.dumps(draw(5000)))
(HERE / "alpha.txt").write_text("0.1")
print("case_001: wrote calibration.json (n=1000), test.json (n=5000), alpha.txt (0.1)")

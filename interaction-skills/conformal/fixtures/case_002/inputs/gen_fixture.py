"""Generate case_002 inputs — a second (n, alpha) pair.

Same construction as case_001 but n=500, alpha=0.05. The two cases
together prove the skill's `k` tracks ⌈(n+1)(1−alpha)⌉ across distinct
inputs rather than returning a hard-coded constant.

case_002: n=500, alpha=0.05  →  k = ⌈501 × 0.95⌉ = 476.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
rng = random.Random(771)


def draw(n):
    # |N(0,1)| — a half-normal, standing in for absolute residuals.
    return [abs(rng.gauss(0.0, 1.0)) for _ in range(n)]


(HERE / "calibration.json").write_text(json.dumps(draw(500)))
(HERE / "test.json").write_text(json.dumps(draw(5000)))
(HERE / "alpha.txt").write_text("0.05")
print("case_002: wrote calibration.json (n=500), test.json (n=5000), alpha.txt (0.05)")

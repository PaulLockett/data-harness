"""conformal — split-conformal prediction quantile + marginal coverage.

Exercises the `conformal` substrate primitive (helpers.py): given
calibration nonconformity scores and a miscoverage level alpha, compute
the conformal quantile q_hat and — on a held-out test set — the empirical
coverage. The contract is Vovk's finite-sample marginal-coverage
guarantee; see SKILL.md and the fixture READMEs for the external anchor.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
if str(_HERE.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent.parent.parent))


def run(inputs_dir: Path) -> dict:
    inputs_dir = Path(inputs_dir)
    from helpers import conformal

    cal = json.loads((inputs_dir / "calibration.json").read_text())
    test = json.loads((inputs_dir / "test.json").read_text())
    alpha_file = inputs_dir / "alpha.txt"
    alpha = float(alpha_file.read_text().strip()) if alpha_file.exists() else 0.1
    return conformal(cal, alpha=alpha, test_scores=test)

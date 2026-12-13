"""Deterministic demo, no randomness required."""
import json
from pathlib import Path
from statistics import mean

samples = list(map(int, Path("samples.txt").read_text().split()))
print(json.dumps({"R1": {"value": mean(samples), "unit": "ms"},
                  "R2": {"value": min(samples), "unit": "ms"}}))

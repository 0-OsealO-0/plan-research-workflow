"""Example custom experiment. Scale observations and compare to a reference."""
import csv
import json
import math
import statistics
from pathlib import Path

params = json.loads(Path("params.json").read_text(encoding="utf-8"))
scale = float(params["scale"])
with open("data.csv", encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))
errors = [scale * float(row["value"]) - float(row["reference"]) for row in rows]
print(json.dumps({"RMSE": {"value": math.sqrt(statistics.mean(e*e for e in errors)), "unit": "V"},
                  "MAE": {"value": statistics.mean(map(abs, errors)), "unit": "V"}}))

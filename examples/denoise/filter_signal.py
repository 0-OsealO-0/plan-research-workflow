"""One deterministic synthetic experiment. Only stdout is used for metrics."""
import json
import math
import os
import random
from pathlib import Path
from statistics import mean

FS = 1000
T = range(5, 1995)


def rms(x):
    return math.sqrt(mean(v * v for v in x))


def signal(freq):
    return [math.sin(2 * math.pi * freq * i / FS) for i in range(2000)]


def smooth(x, width):
    k = width // 2
    return [sum(x[i-k:i+k+1]) / width for i in T]


def gain(width, freq):
    a = math.pi * freq / FS
    return math.sin(width * a) / (width * math.sin(a))


def trial(width, seed):
    rng = random.Random(seed)
    low, high = signal(10), signal(80)
    clean = [a + 0.5 * b for a, b in zip(low, high)]
    noise = [rng.gauss(0, 0.5) for _ in clean]
    noisy = [x + n for x, n in zip(clean, noise)]
    filtered = smooth(noisy, width)
    distortion = [v - clean[i] for i, v in zip(T, smooth(clean, width))]
    residual = smooth(noise, width)
    error = [v - clean[i] for i, v in zip(T, filtered)]
    # Include the finite-sample cross term, which need not vanish.
    mse = rms(distortion)**2 + rms(residual)**2 + 2 * mean(a*b for a, b in zip(distortion, residual))
    if not math.isclose(rms(error)**2, mse, abs_tol=1e-12):
        raise ArithmeticError("inconsistent decomposition")
    return [rms(error), rms(residual), rms(distortion), 100 * abs(gain(width, 80)),
            rms([noise[i] for i in T])], filtered, [clean[i] for i in T]


def study(width, seed):
    if width not in (5, 11):
        raise ValueError("expected a 5 or 11 sample window")
    rows = [trial(width, seed+i)[0] for i in range(30)]
    return {f"R{i}": dict(value=round(mean(values), 6), unit="%" if i == 4 else "")
            for i, values in enumerate(zip(*rows), 1)}


if __name__ == "__main__":
    width = int(Path("width.txt").read_text(encoding="utf-8"))
    print(json.dumps(study(width, int(os.environ["REPRO_SEED"]))))

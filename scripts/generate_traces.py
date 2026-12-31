"""Generate paired, integer-only traces in the order consumed by sweep.py."""
from pathlib import Path
import random

SEED = 20261230
TOKENS = 16
N = 1024
GROUPS = (16, 32, 64, 128)
RATES = (5, 10, 20, 50, 100, 200)  # per thousand
MODES = ("intra_group", "token_burst")
DISTS = ("Distributed", "Clustered")
ROOT = Path(__file__).resolve().parents[1]
TRACES = ROOT / "build" / "traces"


def target(rate):
    return (N * TOKENS * rate + 500) // 1000


def outlier(pair):
    return max(map(abs, pair)) > 7


def token(rate, t, g, mode):
    # Spread the rounding remainder across the stream, then across groups.
    total = target(rate)
    m = (t+1)*total//TOKENS - t*total//TOKENS
    rng = random.Random(SEED + rate*TOKENS + t)
    rare = []
    while len(rare) < m:
        pair = (rng.randint(-127, 127), rng.randint(-127, 127))
        if outlier(pair):
            rare.append(pair)
    common = [(rng.randint(-7, 7), rng.randint(-7, 7)) for _ in range(N-m)]
    # A common exponent across the token preserves Y across group boundaries.
    scales = ([rng.randrange(16)] * (N//g) if mode == "token_burst"
              else [rng.randrange(16) for _ in range(N//g)])
    span = g if mode == "intra_group" else N
    streams = [[], []]
    for offset in range(0, N, span):
        start = offset*m//N
        end = (offset+span)*m//N
        count = end-start
        for data, places in zip(streams, (
                {j*span//count for j in range(count)}, set(range(count)))):
            hi = iter(rare[start:end])
            lo = iter(common[offset-start:offset+span-end])
            data.extend(next(hi if i in places else lo) for i in range(span))
        assert sorted(streams[0][offset:]) == sorted(streams[1][offset:])
    outputs = [sum(a*w*(1 << scales[i//g]) for i, (a,w) in enumerate(pairs))
               for pairs in streams]
    assert outputs[0] == outputs[1]
    assert all(sum(map(outlier, pairs)) == m for pairs in streams)
    return scales, outputs[0], streams


def main():
    if not __debug__:
        raise RuntimeError("Trace validation requires Python assertions")
    TRACES.mkdir(parents=True, exist_ok=True)
    log = []
    for g in GROUPS:
        with (TRACES / f"g{g}.txt").open("w") as f:
            for rate in RATES:
                for mode in MODES:
                    samples = [token(rate, t, g, mode) for t in range(TOKENS)]
                    counts = []
                    for side in range(2):
                        print(TOKENS, g, file=f)
                        count = 0
                        for scales, y, streams in samples:
                            pairs = streams[side]
                            count += sum(map(outlier, pairs))
                            print(y, *scales, *(v for pair in pairs for v in pair), file=f)
                        counts.append(count)
                    assert counts == [target(rate)] * 2
                    line = (f"G={g} {mode} {rate/10:g}% Distributed={counts[0]} "
                            f"Clustered={counts[1]} Y={TOKENS}/{TOKENS} PASS")
                    print(line)
                    log.append(line)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/trace_validation.log").write_text("\n".join(log)+"\n")


if __name__ == "__main__":
    main()

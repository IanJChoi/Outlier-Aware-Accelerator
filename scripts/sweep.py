"""Run one Verilated process per hardware configuration, with 24 streams each."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import subprocess

from generate_traces import (ROOT, TRACES, GROUPS, RATES, MODES, DISTS,
                             N, TOKENS, SEED, target)


def proxy(p, d, g, b, throughput):
    """Analytical Proxy, not post-synthesis. See docs/SPEC.md."""
    l = 16
    k = N//g
    j = k.bit_length()-1
    t = 32+j
    w = 16+t

    def m(n):
        return max(n-1, 0)

    mac = l*4**2 + p*8**2 + (l-1)*11 + (p-1)*18 + k*22 + 48
    fifo = d*w
    state = l*16+l+t+4+k*(22+4+8+1)+32+48
    compare = 4*l*8+p*32+p*k*j+k*8
    mux = (p*w*m(d)+d*w*m(l+1)+b*p*w*(m(l)+1)+k*p*16+26*m(k))
    score = mac+fifo+state+compare+mux
    return dict(proxy_mac=mac, proxy_fifo_bits=fifo, proxy_state=state,
                proxy_compare=compare, proxy_mux=mux, proxy_score=score,
                efficiency_proxy=throughput/score)


def execute(config):
    b, p, d, g = config
    key = "-".join(map(str, config))
    exe = ROOT / "build/trace0" / key / "Vdot_product"
    output = subprocess.check_output([exe, *map(str, config), TRACES / f"g{g}.txt"],
                                     text=True).splitlines()
    conditions = list(product(RATES, MODES, DISTS))
    assert len(output) == len(conditions)
    rows = []
    for (rate, mode, dist), line in zip(conditions, output):
        c, stall, wait, normal, out, occ, peak, full, enq, deq, direct = map(int, line.split())
        assert out == target(rate) and enq == deq and out == deq+direct
        assert normal+out == TOKENS*N and peak <= d and (b or direct == 0)
        assert c > TOKENS*64+stall+wait  # final drain has input_valid low
        if mode == 'intra_group' and g == 16 and dist == 'Clustered':
            assert line == previous
        previous = line
        throughput = TOKENS*N/c
        rows.append(dict(
            mode=mode, distribution=dist, seed=SEED, tokens=TOKENS,
            target_outlier_ratio=rate/1000, actual_outlier_ratio=out/(TOKENS*N),
            outlier_pairs=out, normal_pairs=normal, num_int4_macs=16,
            num_int8_macs=p, fifo_depth=d, group_size=g, bypass=b,
            total_cycles=c, fifo_stall_cycles=stall, fifo_stall_frac=stall/c,
            token_wait_cycles=wait, throughput_pairs_per_cycle=throughput,
            int4_util=normal/(16*c), int8_util=out/(p*c), avg_fifo_occ=occ/c,
            max_fifo_occ=peak, fifo_full_cycles=full, total_enqueues=enq,
            total_dequeues=deq, total_bypasses=direct, **proxy(p,d,g,b,throughput)))
    return rows


def main():
    if not __debug__:
        raise RuntimeError("Sweep validation requires Python assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    configs = list(product((0,1), (1,2,4,8), (2,4,8,16,32), GROUPS))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows = [row for batch in pool.map(execute, configs) for row in batch]
    assert len(rows) == 3840
    path = ROOT / "results/sweep_results.csv"
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)
    print(f"PASS Golden, timing and drain: {len(configs)} configs, "
          f"{len(rows)} streams, {len(rows)*TOKENS} tokens")


if __name__ == "__main__":
    main()

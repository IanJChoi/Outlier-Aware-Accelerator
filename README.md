# Same Outlier Ratio. Different Hardware Performance. Why?

**Moving the same 1,638 outliers to the front of each token cut throughput by 37.83%** in one mixed-precision RTL configuration. Across the sweep, clustering sometimes made the same core faster. The difference depended on how quickly a burst filled the queue and how much work remained when the last beat arrived.

[Experiment report](docs/EXPERIMENT_REPORT.md) · [Hardware specification](docs/SPEC.md) · [All 3,840 measurements](results/sweep_results.csv) · [Trace checks](results/trace_validation.log)

## How the core works

Each beat carries 16 activation–weight pairs. The detector sends a pair to INT4 if both signed codes fit in [−7, 7]. Otherwise it preserves both INT8 codes. A pending mask allows a burst to drain over multiple cycles even when the FIFO is smaller than a beat. Optional direct bypass gives idle INT8 units pending work after older queued pairs have issued.

The accumulator combines matching INT4 and INT8 contributions, aligns group scales, and returns one signed 48-bit dot product per token. Input backpressure keeps unissued pairs from being overwritten.

![Mixed-precision MAC data paths and backpressure](figures/fig1_architecture.svg)

## What changed between runs?

Each stream contains 16 tokens of 1,024 pairs. Within each comparison the pair values and counts are fixed. In `intra_group`, the permutation restarts at every group. In `token_burst`, it spans a token with one common scale. Both preserve the expected dot product.

![Mean outlier count by beat for both placement modes](figures/fig2_outlier_patterns.svg)

## Three findings and two checks

P is the INT8 lane count, D is FIFO depth in pairs and G is group size. Bypass is off unless indicated. Rates are targets. Throughput is useful pairs per simulated cycle.

| Comparison | Conditions | Observed result |
|---|---|---|
| Distributed → Clustered | `token_burst`, 10%, P2 D4 G128 | 15.0588 → 9.3623 **(−37.83%)** |
| Bypass off → on | `intra_group`, Clustered, 5%, P4 D2 G128 | 12.0205 → 14.8004 **(+23.13%)** |
| D2 → D32 | `intra_group`, Distributed, 20%, P1 G64 | Stalls fell from 2,205 to 1,725. Throughput stayed at **4.9039**. |
| Clustered was faster | `intra_group`, 10%, P2 D32 G128 | Distributed took 1,088 cycles, Clustered took 1,072. Both had zero stalls. |
| One beat per group | `intra_group`, G16 | All 240 paired comparisons had identical cycle behavior. |

![Throughput and FIFO stalls for six target ratios](figures/fig3_ratio_vs_stalls.svg)

## What should get bigger?

With a two-entry FIFO and bypass off, the queue can supply at most two pairs per cycle. In the example below, doubling the INT8 pool from four to eight lanes bought no throughput. Bypass helped, while a deeper queue also worked at a different estimated cost.

![Five design alternatives compared by proxy score and throughput](figures/fig4_pareto_tradeoff.svg)

## Reproduce

Use GNU Make, Verilator (tested with 5.032), a C++17 compiler and Python 3. The scripts use the Python standard library. PNG export uses an installed `rsvg-convert` or system librsvg and Cairo. SVG output requires no renderer.

```sh
make test       # 160 RTL configurations, directed and randomized checks
make traces     # deterministic streams and paired-output checks
make sweep      # includes traces and regression, writes results/sweep_results.csv
make plots      # regenerate figures from the CSV
```

For a full run use `make sweep && make plots`. For a single configuration use `make one CONFIG=1-2-8-32` (bypass, P, D, G). Append `TRACE=1` for VCD. The [testbench](tb/test.cpp) checks the 48-bit result, token ID, timing and routing invariants on every sweep.

## Honest limitations

This is a Controlled Synthetic Trace experiment with one seed, one active token and ideal input supply. No real LLM traces or model accuracy measurements are included. Cycles do not establish wall-clock speed or application performance.

**Analytical Proxy, not post-synthesis.** The score combines arithmetic, storage, comparisons and routing with heuristic weights. It cannot establish physical area, power, energy or Fmax.

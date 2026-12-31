# When does outlier clustering reduce throughput?

**Clustering slowed all 320 token-wide comparisons at the 10% and 20% targets.** Under within-group placement at the same two targets, it slowed only 86 of 320 comparisons. A ratio by itself leaves out the time window over which the INT8 path must absorb demand.

[CSV](../results/sweep_results.csv) · [Trace validation](../results/trace_validation.log) · [RTL and cost contract](SPEC.md)

## Experiment and checks

The sweep crosses 16 fixed INT4 lanes with P ∈ {1, 2, 4, 8} INT8 lanes, FIFO depths D ∈ {2, 4, 8, 16, 32} pairs, group sizes G ∈ {16, 32, 64, 128} and bypass B ∈ {0, 1}. These 160 configurations run six rates, two modes and two distributions, yielding **3,840 streams and 61,440 completed tokens**. Each stream uses seed 20261230 and 16 consecutive tokens of 1,024 signed activation–weight pairs. The rate is rounded to an integer count over 16,384 pairs. The generator spreads the remainder across tokens.

- **intra_group** allocates outliers across groups and confines permutations to each group. Each group retains its exponent.
- **token_burst** permutes the entire token. All groups share the token's exponent so relocating a pair preserves its scaled contribution.
- In a span of length L containing m outliers, Distributed uses positions floor(jL/m) and Clustered uses positions j for 0 ≤ j < m. No positions are selected when m is zero. Pairs retain order within each class.

The [generator](../scripts/generate_traces.py) checks the pair multiset, outlier counts and expected output of each paired token. The [C++ model](../tb/test.cpp) computes the dot product sequentially in signed 64-bit arithmetic. Every output tag and all 48 result bits were checked. At each drain, enqueues equaled dequeues, outliers equaled dequeues plus bypasses, and the two paths accounted for 1,024 pairs. A timing model checked handshakes and counters cycle by cycle. All checks passed.

![Patterns reconstructed from CSV counts and placement rules](../figures/fig2_outlier_patterns.svg)

## All 1,920 paired comparisons

Match rows on mode, target rate, P, D, G and B. Compare integer total cycles before rounding throughput. Each triplet gives the number of configurations in which **Clustered was slower / tied / faster** than Distributed. Each cell covers 160 configurations. Counts apply equally to the two distributions.

| Target | Outliers per stream | Actual | intra_group | token_burst |
|---:|---:|---:|---:|---:|
| 0.5% | 82 | 0.5005% | 0 / 160 / 0 | 65 / 95 / 0 |
| 1% | 164 | 1.0010% | 0 / 160 / 0 | 103 / 57 / 0 |
| 2% | 328 | 2.0020% | 4 / 136 / 20 | 124 / 36 / 0 |
| 5% | 819 | 4.9988% | 18 / 76 / 66 | 154 / 3 / 3 |
| 10% | 1,638 | 9.9976% | 35 / 79 / 46 | 160 / 0 / 0 |
| 20% | 3,277 | 20.0012% | 51 / 91 / 18 | 160 / 0 / 0 |
| **Total** | | | **108 / 702 / 150** | **766 / 191 / 3** |

The six targets weight the design grid equally. These frequencies describe the grid and do not estimate the probability of encountering a workload in deployment.

## Reading the counters

Throughput is 16,384 divided by total cycles from the first presentation through the last output transfer. The source continuously presents beats and the sink is always ready. FIFO stall counts blocked input cycles while the current token can still accept beats. Token wait counts cycles with the next input presented after all 64 current beats are accepted. The last token has no successor, so its final drain contributes to total cycles without incrementing token wait.

| Case | Change | Total cycles | FIFO stalls | Token wait | Pairs/cycle |
|---|---|---:|---:|---:|---:|
| 1 | Distributed | 1,088 | 0 | 60 | 15.0588 |
| 1 | Clustered | 1,750 | 694 | 30 | 9.3623 |
| 2 | Bypass off | 1,363 | 307 | 30 | 12.0205 |
| 2 | Bypass on | 1,107 | 51 | 30 | 14.8004 |
| 3 | FIFO 2 | 3,341 | 2,205 | 105 | 4.9039 |
| 3 | FIFO 32 | 3,341 | 1,725 | 555 | 4.9039 |

### 1. A burst exceeds service capacity even when the average fits

**token_burst, 10%, P2 D4 G128 B0.** The stream averages 1,638 / 1,024 ≈ 1.60 outliers per offered beat. Two INT8 lanes can sustain that average, but a full outlier beat demands 16 products. Concentrating the outliers at the front fills the four-entry FIFO. The pending register holds subsequent input until enough lanes issue. Token wait falls by 30 cycles, yet the run takes 662 more cycles. Throughput falls by 1 − 1,088 / 1,750 = **37.83%**.

![Ratio versus stalls and throughput](../figures/fig3_ratio_vs_stalls.svg)

### 2. Bypass makes spare lanes reachable

**intra_group, Clustered, 5%, P4 D2 G128.** Without bypass, at most two queued pairs can issue from the pre-edge queue. Direct routing gives pending outliers access to remaining lanes after older work has issued. The mitigated run bypasses 563 of 819 outliers. Stalls fall by **83.39%**, wait stays at 30 cycles and throughput rises by **23.13%**. The score rises from 5,058 to 8,322. At the same workload, doubling P to eight with D2 and B0 raises the score to 6,326 but leaves throughput at 12.0205.

Across 1,920 comparisons matched on everything except B, bypass reduced cycles in 1,412 and tied in 508. This scheduling result assumes no extra clock period or pipeline stage for the bypass mux.

![Selected alternatives and their local Pareto frontier](../figures/fig4_pareto_tradeoff.svg)

The dashed frontier covers only the five alternatives shown. A design is dominated if another costs no more and delivers at least as much throughput, with one strict improvement. The score sums the five resource columns defined in [SPEC](SPEC.md). Efficiency divides throughput by that score. The highest throughput and the best throughput per proxy unit need not coincide.

### 3. A deeper FIFO moves waiting to the token boundary

**intra_group, Distributed, 20%, P1 G64 B0.** Average demand is 3,277 / 1,024 ≈ 3.20 outliers per beat against one INT8 lane. Increasing depth from 2 to 32 cuts 480 stall cycles but adds 450 token-wait cycles. Subtracting 1,024 accepted beats, stalls and token wait from total cycles leaves 7 versus 37 cycles of final drain. The extra 30 closes the accounting exactly. Both runs take 3,341 cycles, a **0% throughput change**.

## Where the hypothesis fails

With G16 in intra_group, each permutation stays within one beat. The mask positions change, but the number of pairs to issue per beat stays fixed. All 240 comparisons match. At the two lowest intra_group rates all configurations tie.

A reversal occurs at **intra_group, 10%, P2 D32 G128 B0**. Distributed and Clustered each have zero FIFO stalls. Clustered reduces token wait from 60 to 45 and total cycles from 1,088 to 1,072, increasing throughput from 15.0588 to 15.2836. Front-loading group work can give the pool more time to finish before token retirement when buffering absorbs the burst.

## Scope and reproducibility

Run `make sweep && make plots` from the project root. Figure 2 reconstructs input beat positions using the deterministic allocation rule and CSV totals. The CSV contains stream aggregates, not per-cycle waveforms.

Controlled Synthetic Trace, one fixed seed, a single active token, ideal supply and an always-ready sink limit generalization. No real LLM trace, memory hierarchy, accuracy test or end-to-end inference measurement is included. **Analytical Proxy, not post-synthesis.** The equal weighting of bit products, storage and routing is heuristic. Timing closure, wiring, control and physical power costs require separate measurements.

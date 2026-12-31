# Same Outlier Ratio. Different Hardware Performance. Why?

Phase 1 design contract for a cycle-accurate mixed-precision dot-product experiment. The hypothesis is that bursts can exhaust queue space even when average demand fits the INT8 service rate. All results remain to be measured.

## Workload and parameters

| Compile-time parameter | Legal values |
| --- | --- |
| NUM_INT4_MACS (L) | 16 |
| NUM_INT8_MACS (P) | 1, 2, 4, 8 |
| FIFO_DEPTH (D), in individual pairs | 2, 4, 8, 16, 32 |
| GROUP_SIZE (G), in pairs | 16, 32, 64, 128 |
| BYPASS | 0 baseline, 1 mitigated |

One token is a length-1024 dot product. K = 1024/G groups each contain G consecutive pairs. One beat carries 16 pairs in ascending index order and shared metadata. For index i in [0,1023], group_id = floor(i/G), lane = i mod 16. Groups arrive in order starting at zero, with G/16 beats per group and no padding. The unsigned 32-bit token_id starts at zero and increments once per token without wrap within a run. Only one token is active until its result transfers.

Use controlled synthetic integer traces only. For each fixed G and seed, permute whole (activation, weight) pairs within each group, keeping scales and tags fixed. Given m outliers in a group, place them at floor(j G/m) for j = 0 through m-1 in Distributed and at j in Clustered. For m = 0 use no positions. Preserve relative order within each class. Record actual ratio as outlier pairs divided by total pairs. Paired traces must have identical outputs. Keep the same input trace across hardware settings at fixed G. Report changes in grouping or scale separately.
For G = 16 each group is one beat, so within-group permutations preserve the outlier count per beat and produce identical cycle behavior for Distributed and Clustered under identical handshakes.

## Numeric contract

The logical input is (activation, weight, group_scale, token_id, group_id). Activation and weight are signed two's-complement INT8 codes in [-127,127]. Exclude -128. Both use group-wise symmetric quantization with zero point zero. For a real operand x with positive group step s, the code is clamp(roundTiesToEven(x/s), -127, 127). Synthetic traces supply codes directly. Quantization is outside the core.

The activation and weight steps satisfy s_a[g] s_w[g] = 2^(e[g]-8), where group_scale carries unsigned 4-bit e[g] in [0,15], constant throughout the group. Only the product scale is needed. Both paths use this same grid. A pair is normal iff both codes lie in [-7,7]. Narrow both exactly to signed INT4 for normal pairs. Otherwise send both full codes to INT8, including when either code is -8. Never clip or count a pair twice.

For each token t, let N and O partition each group into normal and outlier indices.

    A[t,g] = sum over i in N[t,g] of a[i] * w[i]
    B[t,g] = sum over i in O[t,g] of a[i] * w[i]
    H[t,g] = A[t,g] + B[t,g]
    Y[t]   = sum over g of H[t,g] * 2^e[g]

Output (token_id, Y) as a signed 48-bit integer payload with implicit unit 2^-8. The represented dot product is Y/256. No intermediate rounding, saturation or wrap is allowed.

| Signed quantity | Bits | Maximum absolute value |
| --- | ---: | ---: |
| INT4 product | 8 | 49 |
| INT8 product | 16 | 16,129 |
| INT4 beat reduction | 11 | 784 |
| INT8 cycle reduction per group | 18 | 129,032 |
| Raw group sum including both paths | 22 | 2,064,512 |
| Aligned group and running token sum | 48 | at most 1024 × 16,129 × 32,768 = 541,199,433,728 |

Sign-extend operands to the required product width before multiplication, widen each reduction input before addition, and sign-extend H to 48 bits **before** left shift. The bound also covers every partial sum by the triangle inequality. A signed 64-bit C++ reference can multiply by a positive power of two to avoid shifting negative signed values.

## Modules and cycle contract

Use a single rising-edge clock and synchronous active-high reset. Reset clears all valid bits, occupancy, progress, sums and counters, discards pending work and suppresses transfers. A transfer occurs only on valid AND ready. Sources hold valid and payload stable while blocked.

- **outlier_detector** performs signed range checks on both operands and produces a 16-bit mask.
- **int4_mac_array** multiplies normal lanes and reduces them with zeroes in masked positions, once per accepted beat.
- **Backpressure controller** owns one registered beat with a pending outlier mask, metadata and full operand pairs. It retains only unissued work logically. New arrivals cannot issue outliers until the next cycle.
- **outlier_fifo** stores D records in arrival order. Each contains two INT8 codes, token_id and a log2(K)-bit group_id. Scale resides in the group table. Support simultaneous multiple reads and writes.
- **int8_mac_pool** consumes up to P records per cycle and returns tagged signed products at that cycle's closing edge. No additional pipeline stages or downstream stalls.
- **Tag/Scale Reorder Accumulator** maintains K entries indexed by group_id under the active token_id. Each stores a 22-bit raw sum, 4-bit exponent, 8-bit completed-pair count and a scale-valid bit. Capture scale on first beat and assert consistency thereafter. Merge all same-tag contributions before one update, including coincident INT4 and INT8 returns. Count normal lanes at acceptance and outliers at pool completion, including zero products. Assert matching token, valid group and count <= G.
- **Performance counters** use unsigned 64-bit counters. Reject runs that would overflow any counter.

### Scheduling and mitigation

Let q be pre-edge FIFO occupancy and h the pending mask population. All decisions below use pre-edge state. Select pending lanes in ascending order.

1. Issue r = min(q,P) oldest queued records.
2. Baseline sets b = 0. Mitigated sets b = min(h,P-r) and issues these pending lanes directly to idle INT8 units. This bypass preserves age order because all older queued records issue first.
3. Enqueue f = min(h-b,D-q+r) next pending lanes. Update occupancy to q-r+f. Newly enqueued records cannot be read on this edge. Clear exactly b+f pending bits.
4. Assert input ready when fewer than 64 beats have been accepted for the current token and h = b+f, outside reset. On acceptance replace the drained register with the new beat and mask. Otherwise retain the residual mask. A full outlier beat may drain over multiple cycles even with D = 2. Never require 16 free FIFO slots.
5. Independently retire at most one group per cycle in ascending order when its **pre-edge** completed count equals G. Add the aligned sum to the token accumulator and clear completed_count[g] to zero on that edge to prevent repeated retirement. After final retirement expose the updated sum with output valid in the following cycle. Hold until output ready. Clear token state on output transfer. The next token may start the following cycle.

Use unsigned counts wide enough to represent their inclusive maxima, including 5 bits for h, 7 for beats accepted and ceil(log2(D+1)) for q. Evaluate scheduling arithmetic in widened unsigned temporaries before narrowing. Neither mode changes arithmetic, queue depth or pool width.

## Measurement and verification

For standard runs drive input valid continuously until all beats transfer and hold output ready high. Count C cycles inclusively from first input presentation through last output handshake, including drain and inter-token waits. Sample q before each edge.

| Metric | Definition |
| --- | --- |
| FIFO stall cycles S | input valid, token still accepting beats and h > b+f |
| FIFO stall fraction | S / C |
| Token wait cycles | input valid and all 64 beats already accepted for active token |
| Output stalls | output valid and output ready low, potentially overlapping token wait |
| FIFO statistics | sum(q)/C, maximum q and cycles with q = D |
| Throughput | 1024 × transferred tokens / C in useful pairs per cycle |
| INT4 and INT8 utilization | normal pairs / (16 C) and outlier pairs / (P C) |
| Routing totals | sum of f, r and b separately |

FIFO fullness alone does not imply a stall. On drain require total enqueues = total dequeues, outliers = dequeues + bypasses, and normals + outliers = 1024 per completed token. Compare every output tag and all 48 result bits against an independent direct sum over accepted pairs. Exercise boundary codes, exponent extremes, cancellation, all-normal and all-outlier beats, smallest FIFO, simultaneous tag updates, input gaps and output stalls. Use Verilator and C++ with waveform tracing opt-in only.

## Analytical Proxy, not post-synthesis

Report a resource vector and an optional scalar score. Let J = log2(K), T = 32+J, W = 16+T, B = BYPASS. Count one bit-product per multiplier partial-product bit, one unit per stored bit, one per compared bit and one per single-bit 2-to-1 MUX. Define M(n) = max(n-1,0). Assume register-based queues with fully selectable ports.

    MAC       = L × 4² + P × 8² + (L-1) × 11 + (P-1) × 18 + K × 22 + 48
    FIFO_bits = D × W
    State     = L × 16 + L + T + 4 + K × (22+4+8+1) + 32 + 48
    Compare   = 4 × L × 8 + P × 32 + P × K × J + K × 8
    MUX       = P × W × M(D) + D × W × M(L+1)
                + B × P × W × (M(L)+1) + K × P × 16 + 26 × M(K)
    Score     = MAC + FIFO_bits + State + Compare + MUX
    Efficiency_proxy = useful pairs per cycle / Score

MAC includes representative adder widths. Compare covers range tests, token checks, group decode and completion checks. MUX models queue reads, slot write or hold, optional direct routing, per-group product gating and retirement selection. Tags contribute to queue, pending state, comparisons and routing. Equal unit weights are a heuristic. Report the components alongside the score.

## Honest limitations

Synthetic permutations isolate burstiness under a specific grouping and single-token schedule. They establish neither model accuracy nor application speedup. The core assumes quantized inputs and ideal supply. Memory traffic, quantizer cost and system integration are outside scope. The proxy omits detailed control, counters, shift logic, multi-input reduction implementation, wiring and timing effects. It cannot establish area, power, energy, Fmax or physical efficiency. Cycle counts measure simulated behavior only.

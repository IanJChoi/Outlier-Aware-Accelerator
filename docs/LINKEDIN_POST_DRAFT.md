# LinkedIn post drafts

Choose one hook and the matching language body. The slide guide is for the author.

## English

### Hook A

Same hardware. Same 1,638 outliers. Moving them to the front of each token cut throughput by 37.83%. Why?

### Hook B

I made the FIFO 16× deeper. The accelerator stalled for 480 fewer cycles. Throughput improved by exactly 0%.

### Post

I built a mixed-precision dot-product core in SystemVerilog and ran 3,840 experiments in Verilator. I kept each activation–weight pair intact and changed when the outliers arrived. A C++ reference checked every token's output bit for bit.

Three results changed how I read the performance counters.

1. **Burst timing mattered.** At a 10% target, two INT8 lanes and a four-entry FIFO handled evenly spaced outliers with zero FIFO stalls. Moving the same outliers to the front of each token produced 694 stall cycles. Throughput fell from 15.06 to 9.36 pairs/cycle, down 37.83%.

2. **Idle lanes needed a way to get work.** At 5% with outliers clustered inside each group, a two-entry FIFO could feed only two of four INT8 lanes per cycle. Direct bypass raised throughput by 23.13%. Doubling the INT8 lanes with bypass off gained 0% in that case.

3. **The waiting moved.** At 20% with one INT8 lane and distributed outliers, increasing FIFO depth from 2 to 32 cut stalls from 2,205 to 1,725. Token wait rose from 105 to 555 cycles. The last token took another 30 cycles to drain. Both runs finished in 3,341 cycles.

The surprise? Clustering was sometimes faster. In 150 of 960 within-group comparisons, the clustered stream finished first. With room in the queue, earlier arrivals can leave less work at the token boundary.

My next question when I see a lower stall counter will be simple. Did the last result arrive sooner?

Controlled Synthetic Trace experiment using a single seed and 16 tokens per stream. No real LLM traces. Cost figures are an Analytical Proxy, not post-synthesis.

#ComputerArchitecture #RTL #SystemVerilog #AIAccelerators #Verilator

## 한국어

### Hook A

하드웨어도 같고 이상치도 1,638개로 같았습니다. 이상치를 각 토큰 앞쪽으로 옮겼더니 처리량이 37.83% 떨어졌습니다. 왜일까요?

### Hook B

FIFO를 16배 키웠더니 입력이 막히는 시간이 480사이클 줄었습니다. 처리량 개선은 정확히 0%였습니다.

### 본문

SystemVerilog로 혼합 정밀도 내적 코어를 설계하고 Verilator에서 3,840개 조건을 실험했습니다. 활성값과 가중치의 쌍을 유지한 채 이상치가 들어오는 순서를 바꿨습니다. 모든 토큰의 연산 결과는 C++ 기준 모델과 비트 단위로 대조했습니다.

성능 카운터를 읽는 관점이 달라진 세 가지 결과를 공유합니다.

1. **같은 비율에서도 도착 순서가 중요했습니다.** 목표 이상치 비율 10%, INT8 MAC 2개, FIFO 깊이 4에서 이상치를 고르게 배치하면 FIFO Stall이 0이었습니다. 같은 이상치를 토큰 앞쪽에 몰자 694사이클 동안 입력이 막혔습니다. 처리량은 사이클당 15.06쌍에서 9.36쌍으로 37.83% 감소했습니다.

2. **쉬고 있는 연산기에 일을 전달할 경로가 필요했습니다.** 그룹 안에 이상치를 집중시킨 5% 조건에서 깊이 2의 FIFO는 INT8 MAC 4개 중 최대 2개에만 매 사이클 데이터를 보낼 수 있었습니다. Direct Bypass를 켜자 처리량이 23.13% 증가했습니다. 같은 조건에서 우회를 끄고 INT8 MAC만 8개로 늘렸을 때 개선율은 0%였습니다.

3. **대기하는 위치가 바뀌었습니다.** 이상치를 고르게 분산한 20% 조건에서 INT8 MAC은 1개로 두고 FIFO 깊이를 2에서 32로 늘렸습니다. FIFO Stall은 2,205에서 1,725사이클로 줄었지만 다음 토큰의 대기는 105에서 555사이클로 늘었습니다. 마지막 토큰의 잔여 작업에도 30사이클이 더 걸렸습니다. 두 실행 모두 3,341사이클에 끝났습니다.

예상 밖의 결과도 있었습니다. 그룹 안에서 배치를 바꾼 960쌍 중 150쌍에서는 오히려 이상치를 모아 둔 쪽이 더 빨랐습니다. FIFO에 여유가 있으면 이상치를 일찍 처리해 토큰 끝에 남는 작업을 줄일 수 있었습니다.

앞으로 Stall 카운터가 줄어든 걸 보면 한 가지 더 확인하려고 합니다. 마지막 결과도 더 일찍 나왔을까요?

고정 시드와 스트림당 16개 토큰을 사용한 Controlled Synthetic Trace 실험입니다. 실제 LLM 트레이스는 사용하지 않았습니다. 비용 수치는 합성 전 추정치입니다(Analytical Proxy, not post-synthesis).

#컴퓨터구조 #AI가속기 #RTL #SystemVerilog #Verilator

## Slide guide / 이미지 배치 가이드

Use the full landscape PNGs in numeric order. Keep the titles and footnotes visible. / 가로형 PNG 원본을 번호 순서로 배치하고 제목과 하단 각주를 유지하세요.

| Slide | Asset | Reading cue / 강조점 |
|---|---|---|
| 1 | [Architecture](../figures/fig1_architecture.png) | Follow the green bypass into the INT8 pool. / 초록색 우회 경로를 따라가세요. |
| 2 | [Input patterns](../figures/fig2_outlier_patterns.png) | Compare the two Clustered rows. / 두 집중형 행의 짙은 칸 위치를 비교하세요. |
| 3 | [Performance](../figures/fig3_ratio_vs_stalls.png) | Read the 10% points, then the separate 20% case below. / 10% 지점과 하단의 별도 20% 사례를 구분하세요. |
| 4 | [Trade-offs](../figures/fig4_pareto_tradeoff.png) | Compare A with B and D, then check the cost of E. / 기준 A와 B·D를 비교한 뒤 E의 비용을 확인하세요. |

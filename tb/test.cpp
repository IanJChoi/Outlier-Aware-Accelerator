#include "Vdot_product.h"
#include "verilated.h"
#if VM_TRACE
#include "verilated_vcd_c.h"
#endif
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <iostream>
#include <fstream>
#include <vector>
#include <random>
#include <string>

#ifdef NDEBUG
#error Tests require assertions
#endif

struct Pair {
    int a, w;
    bool normal() const { return -7 <= a && a <= 7 && -7 <= w && w <= 7; }
};
struct Trace {
    std::array<Pair,1024> data{};
    std::array<int,64> scale{};
};
struct Expected {
    int64_t y = 0;
    int normals = 0;
};

// Codes are already quantized. Narrowing either normal operand is exact.
Expected golden(const Trace& t, int G) {
    Expected ref;
    for (int i=0; i<1024; ++i) {
        const auto x = t.data[i];
        assert(x.a >= -127 && x.a <= 127 && x.w >= -127 && x.w <= 127);
        const int e = t.scale[i/G];
        assert(e >= 0 && e <= 15);
        const int64_t factor = int64_t{1} << e;
        ref.normals += x.normal();
        ref.y += int64_t(x.a) * int64_t(x.w) * factor;
    }
    return ref;
}

enum Case { Boundary, Cancel, Normal, Burst, Negative, Collision, Irregular, Mixed, Cases };
Trace generate(int test, int G) {
    Trace t;
    std::mt19937 rng(4271 + test);
    constexpr int edge[] = {-127,-8,-7,0,7,8,127};
    for (int g=0; g<1024/G; ++g)
        t.scale[g] = test==Boundary ? (g%2)*15 : test==Irregular ? rng()%16 : 15;
    for (int i=0; i<1024; ++i) {
        Pair& x = t.data[i];
        switch (test) {
        case Boundary: x = {edge[i%7],edge[(i/7)%7]}; break;
        case Cancel: x = {i%4<2 ? 127 : -7, i%2 ? -7 : 7}; break;
        case Normal: x = {-7,-7}; break;
        case Burst: x = {127,127}; break;
        case Negative: x = {-127,127}; break;
        case Collision: x = i%G==0 ? Pair{-8,11} : Pair{3,5}; break;
        default:
            const int range = rng()%3 ? 7 : 127;
            x = {int(rng()%(2*range+1))-range, int(rng()%(2*range+1))-range};
        }
    }
    return t;
}

// Timing oracle tracks only group numbers. No RTL arithmetic or lane storage.
struct Timing {
    int P, D, G, B;
    int beat=0, pending=0, retiring=0;
    std::deque<int> queue;
    std::array<int,64> completed{};
    uint64_t cycles=0, stalls=0, waits=0, blocked=0, sum=0, peak=0, full=0;
    uint64_t enq=0, deq=0, direct=0, normal=0, outlier=0, collisions=0;
    bool done() const { return retiring==1024/G; }
    void step(const Vdot_product& dut, const Trace& t) {
        const int q = queue.size();
        const int r = std::min(q,P);
        const int b = B ? std::min(pending,P-r) : 0;
        const int f = std::min(pending-b,D-q+r);
        const bool ready = beat<64 && pending==b+f;
        assert(dut.input_ready==ready && dut.output_valid==done());
        ++cycles;
        sum += q;
        peak = std::max(peak,uint64_t(q));
        full += q==D;
        stalls += dut.input_valid && !ready && beat<64;
        waits += dut.input_valid && beat==64;
        blocked += done() && !dut.output_ready;
        if (!done() && completed[retiring]==G) ++retiring;

        const int group = beat*16/G;
        const int previous = beat ? (beat*16-1)/G : 0;
        bool same = b && previous==group;
        for (int i=0; i<r; ++i) {
            const int tag = queue.front();
            queue.pop_front();
            ++completed[tag];
            same |= tag==group;
        }
        completed[previous] += b;
        for (int i=0; i<f; ++i) queue.push_back(previous);
        pending -= b+f;
        enq += f;
        deq += r;
        direct += b;
        if (ready && dut.input_valid) {
            for (int i=0; i<16; ++i) pending += !t.data[beat*16+i].normal();
            completed[group] += 16-pending;
            normal += 16-pending;
            outlier += pending;
            collisions += same && pending<16;
            ++beat;
        }
    }
    void check(const Vdot_product& d) const {
        assert(d.cycles==cycles && d.fifo_stalls==stalls && d.token_wait==waits);
        assert(d.output_stalls==blocked && d.occupancy_sum==sum);
        assert(d.peak==peak && d.full_cycles==full);
        assert(d.enqueues==enq && d.dequeues==deq && d.direct==direct);
        assert(d.normal_pairs==normal && d.outlier_pairs==outlier);
        assert(d.collisions==collisions);
    }
};

int main(int argc, char** argv) {
    assert(argc==5 || argc==6);
    const bool sweep=argc==6;
    const int B=std::atoi(argv[1]), P=std::atoi(argv[2]);
    const int D=std::atoi(argv[3]), G=std::atoi(argv[4]);
    VerilatedContext context;
    context.threads(1);
    Vdot_product dut(&context);
#if VM_TRACE
    context.traceEverOn(true);
    VerilatedVcdC wave;
    dut.trace(&wave, 99);
    wave.open("test.vcd");
#endif
    auto eval = [&](int clk) {
        dut.clk=clk;
        dut.eval();
#if VM_TRACE
        wave.dump(context.time());
#endif
        context.timeInc(1);
    };
    std::vector<Trace> stream;
    std::ifstream input;
    if (sweep) {
        input.open(argv[5]);
        assert(input);
    }
    // Each block is an independent continuous stream. Reset between blocks only.
    int blocks=0;
    while (true) {
        int length=Cases;
        if (sweep) {
            if (!(input >> length)) { assert(input.eof() && blocks==24); break; }
            int group_size;
            input >> group_size;
            assert(group_size==G && length>=16);
            stream.resize(length);
            for (Trace& sample : stream) {
                int64_t expected;
                input >> expected;
                for (int g=0; g<1024/G; ++g) input >> sample.scale[g];
                for (auto& x : sample.data) input >> x.a >> x.w;
                assert(input && golden(sample,G).y==expected);
            }
        }
        dut.reset=1;
        dut.input_valid=0;
        dut.output_ready=0;
        eval(0);
        assert(!dut.input_ready && !dut.output_valid);
        eval(1);
        dut.reset=0;

        Timing model{P,D,G,B};
        std::mt19937 random(832);
        int gaps=0;
        for (int id=0; id<length; ++id) {
            const Trace t=sweep ? stream[id] : generate(id,G);
            const Trace next = id+1<length ? (sweep ? stream[id+1] : generate(id+1,G)) : Trace{};
            const Expected ref=golden(t,G);
            if (!sweep && id==Cancel) assert(ref.y==0);
            if (!sweep && (id==Burst || id==Negative)) assert(std::abs(ref.y)==541199433728LL);
            const auto enq=dut.enqueues, deq=dut.dequeues, bypass=dut.direct;
            const auto normal=dut.normal_pairs, outlier=dut.outlier_pairs;
            const auto hits=dut.collisions, stalls=dut.fifo_stalls;
            int hold = !sweep && id==Irregular ? 9 : 0;
            int gap=0;
            for (int tick=0; ; ++tick) {
                assert(tick<5000);
                const int beat=model.beat;
                // Keep the next token presented during inter-token drain.
                dut.input_valid = !gap && (beat<64 || id+1<length);
                if (gap) { --gap; ++gaps; }
                if (dut.input_valid) {
                    const bool ahead = beat==64;
                    const Trace& src = ahead ? next : t;
                    const int offset = ahead ? 0 : beat*16;
                    dut.token_id=id+ahead;
                    dut.group_id=offset/G;
                    dut.group_scale=src.scale[dut.group_id];
                    for (int i=0; i<16; ++i) {
                        dut.activation[i]=uint8_t(src.data[offset+i].a);
                        dut.weight[i]=uint8_t(src.data[offset+i].w);
                    }
                }
                dut.output_ready = !hold;
                eval(0);
                const bool transfer=dut.output_valid && dut.output_ready;
                if (dut.output_valid) {
                    assert(dut.output_token_id==uint32_t(id));
                    assert(dut.result==(uint64_t(ref.y) & ((uint64_t{1}<<48)-1)));
                    if (hold) --hold;
                }
                if (dut.input_valid && dut.input_ready) {
                    if (!sweep && id==Irregular && beat<63) gap=random()%5;
                    // Delay the second beat until baseline's queued product returns.
                    if (!sweep && id==Collision && beat==0 && !B) gap=1;
                }
                model.step(dut,t);
                eval(1);
                model.check(dut);
                if (transfer) break;
            }
            assert(model.beat==64 && model.pending==0 && model.queue.empty());
            assert(dut.tokens==uint64_t(id+1));
            assert(dut.enqueues-enq==dut.dequeues-deq);
            assert(dut.outlier_pairs-outlier==(dut.dequeues-deq)+(dut.direct-bypass));
            assert((dut.normal_pairs-normal)+(dut.outlier_pairs-outlier)==1024);
            assert(dut.normal_pairs-normal==uint64_t(ref.normals));
            if (!sweep && id==Burst && D==2) assert(dut.fifo_stalls>stalls);
            if (!sweep && id==Collision && G>16) assert(dut.collisions>hits);
            if (G==16) assert(dut.collisions==0);
            model.beat=model.retiring=0;
            model.completed.fill(0);
        }
        if (sweep) {
            assert(dut.output_stalls==0 && dut.tokens==uint64_t(length));
            std::cout << dut.cycles << ' ' << dut.fifo_stalls << ' ' << dut.token_wait
                      << ' ' << dut.normal_pairs << ' ' << dut.outlier_pairs
                      << ' ' << dut.occupancy_sum << ' ' << dut.peak << ' ' << dut.full_cycles
                      << ' ' << dut.enqueues << ' ' << dut.dequeues << ' ' << dut.direct << '\n';
            ++blocks;
            continue;
        }
        assert(gaps>1 && dut.output_stalls==9 && (dut.direct!=0)==bool(B));
        break;
    }
    dut.final();
#if VM_TRACE
    wave.close();
#endif
    if (!sweep) std::cout << "PASS B=" << B << " P=" << P << " D=" << D << " G=" << G
              << " tokens=" << dut.tokens << " collision_edges=" << dut.collisions << '\n';
}

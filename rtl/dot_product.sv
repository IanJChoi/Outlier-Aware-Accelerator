module dot_product #(
    parameter int NUM_INT4_MACS=16, NUM_INT8_MACS=2, FIFO_DEPTH=8, GROUP_SIZE=32, BYPASS=0,
    localparam int J=$clog2(1024/GROUP_SIZE)
) (
    input logic clk, reset, input_valid, output_ready,
    input logic signed [7:0] activation [16], weight [16],
    input logic [31:0] token_id,
    input logic [J-1:0] group_id,
    input logic [3:0] group_scale,
    output logic input_ready, output_valid,
    output logic [31:0] output_token_id,
    output logic signed [47:0] result,
    output logic [63:0] cycles, fifo_stalls, token_wait, output_stalls,
        occupancy_sum, peak, full_cycles, enqueues, dequeues, direct,
        normal_pairs, outlier_pairs, tokens, collisions
);
    localparam int P=NUM_INT8_MACS, D=FIFO_DEPTH;
    initial begin
        assert (NUM_INT4_MACS==16 && P inside {1,2,4,8});
        assert (D inside {2,4,8,16,32} && GROUP_SIZE inside {16,32,64,128});
        assert (BYPASS inside {0,1});
    end
    logic [15:0] mask;
    logic signed [10:0] total;
    logic [47+J:0] issue [P];
    logic [31:0] token [P];
    logic [J-1:0] gid [P];
    logic signed [15:0] product [P];
    logic [4:0] pops, pushes, bypasses;
    logic [$clog2(D):0] occupancy;
    logic done, accepting, collision;
    wire accept = input_valid && input_ready;
    wire transfer = output_valid && output_ready;
    wire [4:0] issued = pops + bypasses;
    wire [4:0] normals = 5'(16-$countones(mask));
    assign output_valid = done && !reset;

    always_ff @(posedge clk) if (accept) begin
        assert (64'(token_id)==tokens);
        for (int i=0; i<16; i++)
            assert (activation[i]!=8'sh80 && weight[i]!=8'sh80);
    end

    outlier_detector detector (.*);
    int4_mac_array base_mac (.*);
    backpressure_controller #(.D(D),.P(P),.J(J),.BYPASS(BYPASS)) control (.*);
    int8_mac_pool #(.P(P),.J(J)) pool (.*);
    tag_scale_accumulator #(.G(GROUP_SIZE),.P(P)) accumulator (.*);
    performance_counters #(.D(D)) counters (.*);
endmodule

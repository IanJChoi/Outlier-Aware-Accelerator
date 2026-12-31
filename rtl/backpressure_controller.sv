module backpressure_controller #(parameter int D=8, P=2, J=5, BYPASS=0) (
    input logic clk, reset, accept, accepting,
    input logic signed [7:0] activation [16], weight [16],
    input logic [31:0] token_id,
    input logic [J-1:0] group_id,
    input logic [15:0] mask,
    output logic input_ready,
    output logic [47+J:0] issue [P],
    output logic [4:0] pops, pushes, bypasses,
    output logic [$clog2(D):0] occupancy
);
    localparam int W=48+J;
    logic [15:0] pending, remaining;
    logic [W-1:0] held [16], incoming [16], front [P];

    outlier_fifo #(.D(D),.P(P),.W(W)) fifo (.*);

    always_comb begin
        int r, b, f;
        r = int'(occupancy) < P ? int'(occupancy) : P;
        b = 0;
        f = 0;
        remaining = pending;
        issue = front;
        incoming = '{default:'0};
        for (int i=0; i<16; i++) begin
            if (pending[i]) begin
                if (BYPASS != 0 && r+b < P) begin
                    issue[r+b] = held[i];
                    b++;
                    remaining[i] = 0;
                end else if (f < D-int'(occupancy)+r) begin
                    incoming[f] = held[i];
                    f++;
                    remaining[i] = 0;
                end
            end
        end
        pops = 5'(r);
        pushes = 5'(f);
        bypasses = 5'(b);
        input_ready = !reset && accepting && remaining == 0;
    end

    always_ff @(posedge clk) begin
        if (reset) pending <= '0;
        else if (accept) begin
            pending <= mask;
            for (int i=0; i<16; i++)
                held[i] <= {token_id,group_id,activation[i],weight[i]};
        end else pending <= remaining;
    end
endmodule

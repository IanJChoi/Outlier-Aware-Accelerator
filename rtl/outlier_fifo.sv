module outlier_fifo #(parameter int D=8, P=2, W=53) (
    input logic clk, reset,
    input logic [4:0] pops, pushes,
    input logic [W-1:0] incoming [16],
    output logic [W-1:0] front [P],
    output logic [$clog2(D):0] occupancy
);
    localparam int A = $clog2(D);
    logic [A-1:0] head, tail;
    logic [W-1:0] mem [D];
    for (genvar i=0; i<P; i++) begin : read_ports
        assign front[i] = mem[A'(int'(head)+i)];
    end
    always_ff @(posedge clk) begin
        if (reset) begin
            occupancy <= '0;
            head <= '0;
            tail <= '0;
        end else begin
            assert (int'(pops) <= int'(occupancy));
            assert (int'(occupancy)-int'(pops)+int'(pushes) <= D);
            occupancy <= (A+1)'(int'(occupancy)-int'(pops)+int'(pushes));
            head <= A'(int'(head)+int'(pops));
            tail <= A'(int'(tail)+int'(pushes));
            for (int i=0; i<16; i++)
                if (i<int'(pushes)) mem[A'(int'(tail)+i)] <= incoming[i];
        end
    end
endmodule

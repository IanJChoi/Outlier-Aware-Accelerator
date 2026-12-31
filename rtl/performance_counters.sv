module performance_counters #(parameter int D=8) (
    input logic clk, reset, input_valid, input_ready, accepting,
    input logic output_valid, output_ready, accept, transfer, collision,
    input logic [4:0] pops, pushes, bypasses, normals,
    input logic [$clog2(D):0] occupancy,
    output logic [63:0] cycles, fifo_stalls, token_wait, output_stalls,
        occupancy_sum, peak, full_cycles, enqueues, dequeues, direct,
        normal_pairs, outlier_pairs, tokens, collisions
);
    logic started;
    function automatic logic [63:0] add(input logic [63:0] value, delta);
        assert (value <= ~delta);
        return value + delta;
    endfunction
    always_ff @(posedge clk) begin
        if (reset) begin
            started <= 0;
            cycles <= 0;
            fifo_stalls <= 0;
            token_wait <= 0;
            output_stalls <= 0;
            occupancy_sum <= 0;
            peak <= 0;
            full_cycles <= 0;
            enqueues <= 0;
            dequeues <= 0;
            direct <= 0;
            normal_pairs <= 0;
            outlier_pairs <= 0;
            tokens <= 0;
            collisions <= 0;
        end else if (input_valid || started) begin
            started <= 1;
            cycles <= add(cycles,1);
            if (input_valid && !input_ready && accepting) fifo_stalls <= add(fifo_stalls,1);
            if (input_valid && !accepting) token_wait <= add(token_wait,1);
            if (output_valid && !output_ready) output_stalls <= add(output_stalls,1);
            occupancy_sum <= add(occupancy_sum,64'(occupancy));
            if (64'(occupancy)>peak) peak <= 64'(occupancy);
            if (int'(occupancy)==D) full_cycles <= add(full_cycles,1);
            enqueues <= add(enqueues,64'(pushes));
            dequeues <= add(dequeues,64'(pops));
            direct <= add(direct,64'(bypasses));
            if (accept) begin
                normal_pairs <= add(normal_pairs,64'(normals));
                outlier_pairs <= add(outlier_pairs,64'd16-64'(normals));
            end
            if (transfer) tokens <= add(tokens,1);
            if (collision) collisions <= add(collisions,1);
        end
    end
endmodule

module tag_scale_accumulator #(parameter int G=32, P=2, J=$clog2(1024/G)) (
    input logic clk, reset, accept, transfer,
    input logic [31:0] token_id, token [P],
    input logic [J-1:0] group_id, gid [P],
    input logic [3:0] group_scale,
    input logic [4:0] normals, issued,
    input logic signed [10:0] total,
    input logic signed [15:0] product [P],
    output logic [31:0] output_token_id,
    output logic signed [47:0] result,
    output logic done, accepting, collision
);
    localparam int K=1024/G;
    logic [6:0] beats;
    logic [J-1:0] next_group;
    logic signed [21:0] raw [K], updated [K];
    logic [7:0] completed_count [K], counts [K];
    logic [3:0] exponent [K];
    logic [K-1:0] scale_valid;
    wire retire = !done && int'(completed_count[next_group]) == G;
    assign accepting = beats < 64;

    // Fold all ports into one next state before writing the table.
    always_comb begin
        updated = raw;
        counts = completed_count;
        collision = 0;
        if (accept) begin
            updated[group_id] += 22'(total);
            counts[group_id] += 8'(normals);
        end
        for (int i=0; i<P; i++) begin
            if (i<int'(issued)) begin
                updated[gid[i]] += 22'(product[i]);
                counts[gid[i]]++;
                if (accept && normals != 0 && gid[i]==group_id) collision = 1;
            end
        end
        if (retire) counts[next_group] = 0;
    end

    always_ff @(posedge clk) begin
        if (reset || transfer) begin
            raw <= '{default:'0};
            completed_count <= '{default:'0};
            scale_valid <= '0;
            next_group <= '0;
            result <= '0;
            beats <= '0;
            done <= 0;
            output_token_id <= '0;
        end else begin
            raw <= updated;
            completed_count <= counts;
            if (accept) begin
                assert (int'(group_id) == int'(beats)/(G/16));
                assert (beats == 0 || token_id == output_token_id);
                assert (!scale_valid[group_id] || exponent[group_id]==group_scale);
                exponent[group_id] <= group_scale;
                scale_valid[group_id] <= 1;
                output_token_id <= token_id;
                beats <= beats + 1'b1;
            end
            for (int i=0; i<P; i++)
                if (i<int'(issued)) begin
                    assert (token[i]==output_token_id && scale_valid[gid[i]]);
                    assert (int'(counts[gid[i]]) <= G);
                end
            if (accept) assert (int'(counts[group_id]) <= G);
            if (retire) begin
                assert (scale_valid[next_group]);
                result <= result + (48'(raw[next_group]) <<< exponent[next_group]);
                next_group <= next_group + 1'b1;
                done <= &next_group;
            end
        end
    end
endmodule

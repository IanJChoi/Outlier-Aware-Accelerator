module int4_mac_array (
    input logic signed [7:0] activation [16], weight [16],
    input logic [15:0] mask,
    output logic signed [10:0] total
);
    logic signed [7:0] product [16];
    for (genvar i=0; i<16; i++) begin : multiply
        wire signed [7:0] a = 8'($signed(activation[i][3:0]));
        wire signed [7:0] w = 8'($signed(weight[i][3:0]));
        assign product[i] = mask[i] ? 8'sd0 : a * w;
    end
    always_comb begin
        total = '0;
        for (int i=0; i<16; i++) total += 11'(product[i]);
    end
endmodule

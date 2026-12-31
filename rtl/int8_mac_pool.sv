module int8_mac_pool #(parameter int P=2, J=5) (
    input logic [47+J:0] issue [P],
    output logic [31:0] token [P],
    output logic [J-1:0] gid [P],
    output logic signed [15:0] product [P]
);
    for (genvar i=0; i<P; i++) begin : multiply
        wire signed [15:0] a = 16'($signed(issue[i][15:8]));
        wire signed [15:0] w = 16'($signed(issue[i][7:0]));
        assign {token[i],gid[i]} = issue[i][47+J:16];
        assign product[i] = a * w;
    end
endmodule

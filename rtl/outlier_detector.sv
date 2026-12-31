module outlier_detector (
    input logic signed [7:0] activation [16], weight [16],
    output logic [15:0] mask
);
    for (genvar i=0; i<16; i++) begin : detect
        assign mask[i] = activation[i] < -8'sd7 || activation[i] > 8'sd7 ||
                         weight[i] < -8'sd7 || weight[i] > 8'sd7;
    end
endmodule

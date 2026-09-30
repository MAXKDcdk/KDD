`timescale 1ns/1ps
module tb;
    reg clk = 0, reset = 0, data_in = 0;
    wire [3:0] data_out;
    reg [3:0] expected = 0;
    reg [15:0] pattern = 16'b1011001011100101;
    integer i;
    top_module dut (.clk(clk), .reset(reset), .data_in(data_in), .data_out(data_out));
    always #5 clk = ~clk;

    task check;
        begin
            if (data_out !== expected) begin
                $display("FAIL: time_ns=%0d clk=%b reset=%b data_in=%b expected=%b actual=%b", $time, clk, reset, data_in, expected, data_out);
                $finish;
            end
        end
    endtask

    task step;
        input rst, bit_in;
        begin
            @(negedge clk);
            reset = rst;
            data_in = bit_in;
            @(posedge clk);
            if (rst) expected = 0;
            else expected = {expected[2:0], bit_in};
            #1; check;
        end
    endtask

    initial begin
        step(1, 1);
        repeat (6) step(0, 0);
        repeat (6) step(0, 1);
        for (i = 0; i < 16; i = i + 1) step(0, pattern[i]);
        // 边沿之间改变输入不能立刻改变寄存器输出。
        @(negedge clk);
        #1; data_in = ~data_in;
        #1; check;
        @(posedge clk);
        expected = {expected[2:0], data_in};
        #1; check;
        // 填充非零值后检查同步复位。
        repeat (4) step(0, 1);
        @(negedge clk);
        #1; reset = 1;
        #1; check;
        @(posedge clk);
        expected = 0;
        #1; check;
        step(0, 1);
        step(0, 0);
        step(1, 0);
        $display("PASS");
        $finish;
    end
    initial begin
        #3000;
        $display("FAIL: testbench timeout");
        $finish;
    end
endmodule

`timescale 1ns/1ps
module tb;
    reg clk = 0, reset = 0, enable = 0;
    wire [3:0] count;
    reg [3:0] expected = 0;
    integer i;
    top_module dut (.clk(clk), .reset(reset), .enable(enable), .count(count));
    always #5 clk = ~clk;

    task check;
        begin
            if (count !== expected) begin
                $display("FAIL: time_ns=%0d clk=%b reset=%b enable=%b expected=%0d actual=%0d", $time, clk, reset, enable, expected, count);
                $finish;
            end
        end
    endtask

    task step;
        input rst, en;
        begin
            @(negedge clk);
            reset = rst;
            enable = en;
            @(posedge clk);
            if (rst) expected = 0;
            else if (en) expected = expected + 4'd1;
            #1;
            check;
        end
    endtask

    initial begin
        step(1, 1);
        step(0, 0);
        // 连续计数覆盖溢出，再检查多次保持与间歇使能。
        for (i = 0; i < 20; i = i + 1) step(0, 1);
        repeat (3) step(0, 0);
        repeat (4) begin step(0, 1); step(0, 0); end
        // 非零时在边沿之间拉高复位，输出必须等到上升沿才清零。
        @(negedge clk);
        #1; reset = 1; enable = 1;
        #1; check;
        @(posedge clk);
        expected = 0;
        #1; check;
        step(0, 1);
        step(1, 0);
        step(0, 0);
        $display("PASS");
        $finish;
    end
    initial begin
        #3000;
        $display("FAIL: testbench timeout");
        $finish;
    end
endmodule

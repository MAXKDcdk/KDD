`timescale 1ns/1ps
module tb;
    reg clk = 0;
    reg reset = 0;
    reg enable = 0;
    wire [3:0] count;
    reg [3:0] expected = 0;
    integer i;

    counter4 dut (.clk(clk), .reset(reset), .enable(enable), .count(count));
    always #5 clk = ~clk;

    task check;
        input [3:0] wanted;
        begin
            // 使用 !==，把 X/Z 也当作错误。
            if (count !== wanted) begin
                $display("FAIL: time=%0t expected=%0d actual=%0d", $time, wanted, count);
                $fatal(1, "Counter mismatch");
            end
        end
    endtask

    task step;
        input rst;
        input en;
        begin
            @(negedge clk);
            reset = rst;
            enable = en;
            @(posedge clk);
            if (rst) expected = 0;
            else if (en) expected = expected + 4'd1;
            // 等待非阻塞赋值更新，避免采样竞争。
            #1;
            check(expected);
        end
    endtask

    initial begin
        step(1, 1);
        step(0, 0);
        // 连续递增覆盖 15 -> 0 的回绕。
        for (i = 0; i < 20; i = i + 1) step(0, 1);
        step(0, 0);
        step(0, 0);

        // 在下降沿后拉高复位，必须等到上升沿才清零。
        @(negedge clk);
        #1;
        reset = 1;
        enable = 1;
        #1;
        check(expected);
        @(posedge clk);
        expected = 0;
        #1;
        check(expected);
        step(0, 1);
        step(1, 0);
        step(0, 0);
        $display("PASS");
        $finish;
    end

    // 防止 testbench 意外永久等待。
    initial begin
        #2000;
        $fatal(1, "FAIL: testbench timeout");
    end
endmodule

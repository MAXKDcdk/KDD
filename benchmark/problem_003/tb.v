`timescale 1ns/1ps
module tb;
    reg clk = 0, reset = 0, in = 0;
    wire out;
    reg expected = 0;
    reg initialized = 0;
    // 仅记录外部可观测上下文，不依赖 DUT 内部状态名称。
    reg [8*40-1:0] phase = "initial";
    time last_posedge = 0;
    integer cycle = 0;
    top_module dut (.clk(clk), .reset(reset), .in(in), .out(out));
    always #5 clk = ~clk;
    always @(posedge clk) begin
        last_posedge = $time;
        cycle = cycle + 1;
    end

    task check;
        begin
            if (out !== expected) begin
                $display("FAIL: time_ns=%0d phase=%0s cycle=%0d last_posedge_ns=%0d clk=%b reset=%b in=%b expected=%b actual=%b",
                         $time, phase, cycle, last_posedge, clk, reset, in, expected, out);
                if (phase == "before_posedge_hold")
                    $display("CONTEXT: Inputs changed at negedge; no new posedge yet. Output must retain the previous state value, including when synchronous reset is asserted.");
                else
                    $display("CONTEXT: Sampled 1 ns after posedge, after nonblocking state updates; expected follows the specified state transition or synchronous reset.");
                $finish;
            end
        end
    endtask

    task step;
        input rst, value;
        begin
            @(negedge clk);
            reset = rst;
            in = value;
            phase = "before_posedge_hold";
            // 防止错误地将 Moore 输出直接连接到输入或异步复位。
            #1;
            if (initialized) check;
            @(posedge clk);
            if (rst) expected = 0;
            else if (!expected && value) expected = 1;
            else if (expected && !value) expected = 0;
            phase = "after_posedge_update";
            #1; check;
            initialized = 1;
        end
    endtask

    initial begin
        step(1, 1);
        repeat (3) step(0, 0);
        step(0, 1);
        repeat (3) step(0, 1);
        step(0, 0);
        repeat (5) begin step(0, 1); step(0, 0); end
        step(0, 1);
        // 在 S1 且输入为 1 时复位，检查复位优先级和同步性。
        step(1, 1);
        step(1, 0);
        step(0, 1);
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

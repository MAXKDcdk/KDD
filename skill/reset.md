# 复位规则
- 高有效复位用 if (reset)，低有效复位用 if (!reset_n)。
- 同步复位仅在时钟有效边沿处理：always @(posedge clk)。
- 异步高有效复位：always @(posedge clk or posedge reset)。
- 异步低有效复位：always @(posedge clk or negedge reset_n)。
- 不擅自改变题目规定的同步性、有效电平和复位值。
- 复位通常优先于使能；需要复位的寄存器必须完整赋值。

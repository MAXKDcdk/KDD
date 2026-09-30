# 移位寄存器规则
- 左移：原有位向高位移动，最高位丢弃；串行输入进入最低位 LSB。
- 右移：原有位向低位移动，最低位丢弃；串行输入进入最高位 MSB。
- 4 位左移、data_in 进入 LSB：`data_out <= {data_out[2:0], data_in};`
- 4 位右移、data_in 进入 MSB：`data_out <= {data_in, data_out[3:1]};`
- 必须根据题目中的 left/right 确认方向，同时确认 data_in 进入 LSB 还是 MSB；不要只根据 shift 一词猜方向。
- 修复时检查拼接顺序、切片范围及实际位宽，只修改必要逻辑，保持接口、复位和时序要求。

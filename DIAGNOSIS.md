# Benchmark 诊断记录

本次先检查已有文件，再增加诊断上下文与修复提示；没有修改模型、推理参数、生成提示、Skill、验证通过标准或重试上限。

## 原始证据保留

诊断前磁盘上的实验日志、所有 RTL、汇总、三个 testbench 和原 prompts.py 已复制到：
`logs/diagnosis_before_20260930_152059/`。
这是本次读取的磁盘快照；历史各次运行耗时可能不同，以快照为准。

problem_003 的 attempt 1、2、3、4 和 final.v 的 SHA-256 完全相同：
`43A188AB1F01401A4579684A69B4B19CB9ABC2DFFA8A3A350B83742AD855B7D9`。

## problem_003 逐轮结论

| 候选 | 实际变化 | 失败原因 |
|---|---|---|
| attempt 1 | 首次生成 | `always @(posedge clk or posedge reset)` 实现了异步复位，与同步复位要求冲突 |
| attempt 2 | 与 attempt 1 字节相同 | 异步复位未修复，仍在相同时间失败 |
| attempt 3 | 与 attempt 2 字节相同 | 相同原因 |
| attempt 4 / final.v | 与 attempt 3 字节相同 | 相同原因，达到三次修复上限 |

`state` 在时序块中用非阻塞赋值更新，`next_state` 在组合块中先默认保持，再实现 S0/in=1 → S1、S1/in=0 → S0。状态转换正确。
`out = (state == S1)` 根据当前状态生成，不是根据 next_state；没有额外输出寄存器导致的晚一拍。`out=0` 的默认赋值随后被覆盖，虽冗余，但不是这次失败原因。

时序重建：

| 时间 | 事件 | 同步复位规范要求 | 原 RTL 行为 |
|---|---|---|---|
| 205 ns | 上升沿，in=1，reset=0 | 进入 S1，out=1 | 正确，out=1 |
| 210 ns | 下降沿，testbench 设置 reset=1、in=1 | 尚未到上升沿，应保持 S1/out=1 | reset 上升沿立即触发状态清零，out=0 |
| 211 ns | 延迟 1 ns 后进行边沿间保持检查 | expected=1 | actual=0，FAIL |
| 215 ns | 下一个上升沿（原错误仿真此前已结束） | 此时才应该复位到 S0/out=0 | — |

原日志 `%0t` 以 1 ps 精度显示 `211000`，对应 211 ns，不是 211000 ns。
testbench 在 negedge 改输入，1 ns 后检查保持；在 posedge 更新软件期望值，1 ns 后才采样 DUT。DUT 的 NBA 更新和组合传播在采样前已完成，没有发现 posedge 采样竞争。expected=1 符合规范，不能为了让错误 RTL 通过而改为 0。

## 修改范围和诊断实证

- 三个 tb.v 只增加失败打印的时间、时钟和输入上下文。FSM 额外记录 phase、最近上升沿、周期编号和采样语义；测试激励、延时、期望计算和通过条件均未更改。
- `agent/prompts.py` 仅修改 repair prompt：要求结合采样阶段定位故障，区分同步/异步复位、当前/下一状态及额外延迟，禁止对失败候选原样返回。没有写入本题正确 RTL。
- verifier 原本就完整保留 stdout/stderr，并将其传递给 repair。因此无需增加参考实现或修改 verifier；增强的 testbench 信息会自然进入 feedback 和 JSON history。
- 新增的上下文只涉及 testbench 已知输入、期望输出及采样阶段，不读取 DUT 内部状态，也不向模型发送 reference RTL。

在临时目录做因果检查：原 RTL 在旧、新 TB 中均 FAIL；仅去除异步复位触发的临时候选在旧、新 TB 中均 PASS；把输出错误改成 next_state 的候选在旧、新 TB 中均 FAIL。临时候选没有放进 Agent，也没有传给模型。结果保存在 `logs/diagnosis_checks.json`。

新反馈示例（重放原失败 RTL）：

```text
FAIL: time_ns=211 phase=before_posedge_hold cycle=21 last_posedge_ns=205 clk=0 reset=1 in=1 expected=1 actual=0
CONTEXT: Inputs changed at negedge; no new posedge yet. Output must retain the previous state value, including when synchronous reset is asserted.
```

## Baseline 公平性

两侧均使用 `OllamaLLM(model)`，默认 `qwen2.5-coder:7b`；HTTP 地址一致，`stream=false`、`temperature=0.0`、超时 180 秒一致，其余推理参数均未显式覆盖。没有设置独立的会话上下文。

两侧的纯代码提取均在 `OllamaLLM.generate()` 内执行，使用同一段 Verilog/SystemVerilog/无语言标签代码围栏提取逻辑。Generator 额外做的只是去除首尾空白并添加换行。测试也确认相同 HTTP 响应经过两条路径得到等价 RTL；不需要另加提取函数或修改模型层。

已有 baseline.v 都是 RTL，没有残留 Markdown 围栏或围栏外的解释文字。三题实际失败原因：

| 题目 | Baseline 的问题 |
|---|---|
| 001 | count 同时被时序块和 `assign count = count % 16` 驱动，编译失败 |
| 002 | `data_out <= shift_reg` 取的是移位前的旧寄存器值，输出晚一拍；另外用了异步复位 |
| 003 | `typedef enum reg [1:0] state_t { ... } state_t;` 声明语法错误；另外用了异步复位 |

Baseline 生成阶段只发送 `baseline_prompt(problem)`，该函数原样返回 problem；仅调用一次 generate，生成后 verify 一次，不加载 Skill、不修复、不重试，也不将评分反馈交回模型。
现有证据没有发现提取或模型配置不公平。三题失败不能归因于格式清理差异。
固定先运行 baseline 可能包含冷启动耗时，因此耗时不是严格的推理速度对照；本次保持实验顺序和参数不变。原始 HTTP 响应未归档，历史输出是否曾带围栏无法追溯，但保存的编译输入及同一处理路径可核查。

## 重跑

执行 `python benchmark_runner.py --real-llm`，最终结果见 `logs/benchmark_results.json`，逐题详情见 `logs/benchmark/problem_XXX/result.json`。

| 题目 | Baseline | Agent | Agent attempts / retries | Baseline / Agent 秒 |
|---|---|---|---|---|
| 001 | FAIL | PASS | 1 / 0 | 11.97 / 4.53 |
| 002 | FAIL | FAIL | 4 / 3 | 12.41 / 19.48 |
| 003 | FAIL | PASS | 2 / 1 | 18.96 / 15.67 |

Baseline 0/3，Agent 2/3，Gain +2。总通过数未提高，成功题目发生变化，不能宣称整体改进。

本次 FSM 第一次仍为异步复位，第二次由模型自行将 `always @(posedge clk or posedge reset)` 改为 `always @(posedge clk)`，其余代码不变，验证通过。因果诊断与实际模型修复一致。

problem_002 本次首次输出仍是右移，`data_in` 放入最高位。修复后模型增加了 shift_reg，但仍保留错误方向；在 86 ns，data_in=1，expected=0001、actual=1000。最终仍失败，应如实记录。仅此一次实验不足以归因于提示词中的某一句话；本次不继续调参以追求特定分数。

## 后续实验：错误类型驱动的移位修复

新增轻量分类器和定向 Skill 后，以相同模型重新批测。题目、testbench、模型参数和 Baseline 未修改。
上一轮日志备份在 `logs/before_shift_repair_20260930_152956/`。

初版规则只识别 `{data_in, reg[3:1]}`。实际模型另一次生成 `{data_in, reg[2:0]}`，仍把输入放在 MSB，但初版漏判；该次实验已保存在 `logs/shift_rule_narrow_20260930_153140/`。现规则按切片长度推导拼接宽度，同时要求明确的题意及同次仿真中的 LSB/MSB 错位证据，不依赖 problem_id。已为此变体补充回归测试。

最终运行 `python benchmark_runner.py --real-llm` 的结果：

| 题目 | Baseline | Agent | attempts / retries |
|---|---|---|---|
| 001 | FAIL | PASS | 1 / 0 |
| 002 | FAIL | PASS | 2 / 1 |
| 003 | FAIL | PASS | 2 / 1 |

Baseline 0/3，Agent 3/3，Gain +3。中间运行的 Baseline 001 曾 PASS，故这些是单次实验结果，不代表固定通过率。

problem_002 首轮日志确认 `base_error_type=SIMULATION_FAIL`、`classified_error_type=SHIFT_DIRECTION_ERROR`、`loaded_skills=["shift_register.md"]`。定向提示只使用该动态 Skill；首次生成仍保留原基础 Skill 策略。
模型第二次自行将 `{data_in, data_out[2:0]}` 改成 `{data_out[2:0], data_in}`，其余 RTL 不变，验证 PASS。分类器和 Agent 没有直接改写生成代码。
problem_003 首轮仍是通用 SIMULATION_FAIL，没有加载移位 Skill，通用 fallback 第二次修复后 PASS。六项分类/回退测试、实际日志字段与 JSON 一致性检查通过。

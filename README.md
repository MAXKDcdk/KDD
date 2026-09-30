# RTL Agent 最小工程

面向 RTL Track 的学习原型：自然语言题目 → 模型生成 RTL → Icarus 编译/仿真 → 错误反馈 → 最多三次修复。当前使用 MockLLM 跑通闭环，无第三方 Python 依赖，无 UI、RAG、Docker 或多智能体。

**MockLLM 只返回内置 counter4 示例，并不理解任意题目。** 可通过 `--real-llm` 切换到本地 Ollama。本工程不声明已满足赛事全部要求，正式参赛前应另行核对赛题和评测规范。Icarus 验证的是语法和 testbench 行为，不等于综合、时序或上板验证。

## 目录与文件职责

```text
rtl-agent/
├── agent/
│   ├── __init__.py       # Python 包标记
│   ├── generator.py      # 加载必要 Skill，发起一次生成
│   ├── repair.py         # 发起一次基于错误反馈的修复
│   └── prompts.py        # baseline / generation / repair 提示词
├── tools/
│   ├── __init__.py       # Python 包标记
│   └── verifier.py       # 编译、仿真、超时和错误分类
├── model/
│   ├── __init__.py       # Python 包标记
│   └── llm.py            # LLM.generate 接口、MockLLM 与 OllamaLLM
├── skill/
│   ├── common.md         # 通用可综合 RTL 规则
│   ├── reset.md          # 复位同步性、极性及优先级
│   ├── width.md          # 位宽、截断和符号规则
│   └── fsm.md            # 状态机规则（按题目关键词加载）
├── examples/
│   ├── problem.txt       # 4 位计数器题目及明确的模块接口
│   └── tb.v              # 自动判定 PASS/FAIL 的独立测试平台
├── benchmark/
│   ├── problem_001/      # top_module：4 位同步加法计数器，含 problem.txt / tb.v
│   ├── problem_002/      # top_module：4 位左移寄存器，含 problem.txt / tb.v
│   └── problem_003/      # top_module：两状态 FSM，含 problem.txt / tb.v
├── benchmark_runner.py   # 同模型批量对照、独立验证及结果汇总
├── workspace/            # 生成的 RTL；.gitkeep 保留空目录
├── logs/                 # JSON 日志；.gitkeep 保留空目录
├── run_baseline.py        # 仅题目、单次生成、不验证、不修复
├── run_agent.py           # 主流程、重试上限、产物和日志
├── requirements.txt       # 当前无需第三方 Python 包
├── .gitignore            # 忽略缓存及运行产物
└── README.md             # 安装、运行与扩展说明
```

包标记文件实际名称是 `__init__.py`，前后各两个下划线。

## Windows + VS Code 环境

### 1. Python

使用 Python 3.10 或以上。当前机器已检测到 Python 3.12.5，可跳过安装。
从 [Python Windows 下载页](https://www.python.org/downloads/windows/) 安装 Python。
使用 Python Install Manager 时，可按 [官方 Windows 文档](https://docs.python.org/3/using/windows.html) 管理运行时；若选用传统安装器，勾选 Add python.exe to PATH。
安装后重启 VS Code，在“终端 → 新建终端”打开 PowerShell，检查：

```powershell
python --version
```

在 VS Code 中选择“文件 → 打开文件夹”，打开本 `rtl-agent` 目录。可安装 Microsoft 的 Python 扩展，再通过 `Python: Select Interpreter` 选择 Python 3.10+。
本项目无需虚拟环境或 pip 安装即可运行；`requirements.txt` 仅说明当前无额外依赖。

### 2. Icarus Verilog

**当前机器已发现 `C:\iverilog\bin\iverilog.exe`，无需重新安装。** 在当前 VS Code PowerShell 终端执行：

```powershell
$env:PATH = 'C:\iverilog\bin;' + $env:PATH
iverilog -V
vvp -V
```

这只影响当前终端。要永久生效，在 Windows“编辑账户的环境变量”中，将实际安装的 `bin` 目录新增到用户 Path，然后关闭并重新打开 VS Code。

如果换到尚未安装 Icarus 的 Windows 机器，可安装 [MSYS2](https://www.msys2.org/)，在其 UCRT64 终端更新软件包，并安装预编译工具：

```bash
pacman -Syu
# 若更新提示关闭终端，重新打开 UCRT64 后再次执行更新，再安装：
pacman -S mingw-w64-ucrt-x86_64-iverilog
```

将实际 MSYS2 安装路径下的 `ucrt64\bin` 加到 Windows 用户 Path（默认通常为 `C:\msys64\ucrt64\bin`），重启 VS Code 并执行上述版本检查。
参考 [MSYS2 Icarus 软件包](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-iverilog) 和 [Icarus 官方安装说明](https://steveicarus.github.io/iverilog/usage/installation.html)。

## 第一次运行

若终端还位于外层 `rtl-930`，先执行 `cd .\rtl-agent`。进入工程后：

```powershell
python run_baseline.py
python run_agent.py
```

Baseline 只传入题目文本，一次生成 `workspace/baseline.v`，时间记录在 `logs/baseline.json`。状态是 `NOT_VERIFIED`，不能把它当作验证通过。

正常输出示例（时间因机器而异）：

```text
Baseline saved: workspace/baseline.v | NOT_VERIFIED | wall_time=0.001s
Attempt 1: PASS (NONE)
PASS | attempts=1 | retries=0 | wall_time=0.100s | error_type=NONE
Result saved: logs/result.json; RTL saved: workspace/final.v
```

演示自动修复：

```powershell
python run_agent.py --mock-fail-first
```

```text
Attempt 1: FAIL (SYNTAX_ERROR)
Attempt 2: PASS (NONE)
PASS | attempts=2 | retries=1 | wall_time=0.150s | error_type=NONE
Result saved: logs/result.json; RTL saved: workspace/final.v
```

该选项让 Mock 首次少输出一个分号，第二次返回正确 RTL，用于演示错误反馈链路；它不代表真实模型已经学会修复。

工具缺失时会显示安装/PATH 提示，写入 `FAIL / UNKNOWN_ERROR` 日志并停止，不消耗无意义的模型修复。Agent 成功退出码为 0，失败为 1。

## 验证与日志约定

### 本地 Ollama 模式

先启动 Ollama 应用；若没有后台服务，在单独终端运行 `ollama serve` 并保持运行。
首次使用时下载模型，然后在工程目录执行：

```powershell
ollama pull qwen2.5-coder:7b
python run_baseline.py --real-llm
python run_agent.py --real-llm
```

两个入口共用 `model/llm.py` 的 `DEFAULT_MODEL`，默认是 `qwen2.5-coder:7b`。
适配器通过 Python 标准库访问 `http://localhost:11434/api/generate`，使用 `stream=false`、`temperature=0`，请求超时为 180 秒；读取 `response` 并提取 Verilog/SystemVerilog 代码块。
接口格式参考 [Ollama 官方文档](https://docs.ollama.com/api/generate)。服务不可达、模型缺失和超时会给出中文错误。无需新增 pip 依赖。
`--real-llm` 与 `--mock-fail-first` 互斥。不带参数时仍使用 Mock；真实模型的生成结果与修复次数不保证和 Mock 示例一致。

### 判定与记录

- 编译使用 `iverilog -g2012 -s tb -o sim.vvp design.v tb.v`，随后 `vvp sim.vvp`。编译和仿真分别最多等待 10 秒。
- `tb.v` 顶层模块必须名为 `tb`。通过时输出独立的 `PASS` 行；失败时输出 FAIL 并使用 `$fatal(1, ...)`。验证器要求退出码为零、存在 PASS 行且没有 FAIL/FATAL/ERROR 标记。
- 示例覆盖清零、复位优先级、使能保持、加一、回绕及复位只能在上升沿生效，使用 `!==` 识别未知值。
- `attempts` 是验证次数（最多 4），`retries` 是修复调用次数（最多 3）。模型在首次验证前失败时，attempts 为 0。
- `wall_time` 单位是秒，包含题目和 Skill 读取、模型调用、RTL 写入、验证及修复；不包含最后写日志和打印耗时。
- 错误类型：`SYNTAX_ERROR`（编译器报告 syntax error）、`COMPILE_ERROR`（其他编译错误或编译超时）、`SIMULATION_FAIL`（行为错误、无 PASS 或仿真超时）、`UNKNOWN_ERROR`（工具缺失、文件/模型异常）。成功时为 `NONE`。
- `logs/result.json` 保存最终 status、passed、attempts、retries、wall_time、error_type、feedback、final_rtl，以及每轮 history（含编译/仿真 stdout/stderr）。最终成功时之前的错误仍保留在 history 中。
- `workspace/design.v` 是当前候选；`workspace/final.v` 是本轮最后候选；`workspace/attempt_N.v` 保存每轮候选。失败时 final.v 也会保留，不能据文件存在判断通过。
- 再次运行会覆盖同名日志和 RTL；旧的较大编号 attempt 文件可能保留，以当前 result.json 的 history 为准。
- 所有文件按 UTF-8 读写，路径相对脚本定位，支持从其他目录启动。编译在独立临时目录运行，使用简单文件名兼容 Windows 中文工程路径。第一版只支持单个自包含设计文件和一个自包含 testbench。

编译/运行流程可参阅 [Icarus 官方入门文档](https://steveicarus.github.io/iverilog/usage/getting_started.html)。PASS 仅代表给定 testbench 的覆盖范围，第一版未实现对生成 RTL 的作弊检测。

## 跑通以后

### 批量对照实验

在工程目录的 PowerShell 中运行（Icarus 已加入 PATH 时可省略第一行）：

```powershell
$env:PATH = 'C:\iverilog\bin;' + $env:PATH
python benchmark_runner.py --real-llm
```

默认真实模型为 `qwen2.5-coder:7b`；可用 `--model 模型名` 同时修改两侧模型。
脚本自动按名称排序遍历 `benchmark/problem_*`，每题先 baseline 后 agent：

- Baseline 只发送原题，一次生成，不加载 Skill、不修复、不重试；生成后调用一次验证器用于统计。
- Agent 复用 `run_agent.run()` 及既有 generator / skill / verifier / repair，最多修复 3 次（最多验证 4 次）。
- 两侧使用相同模型与采样设置。每题异常记录为失败，继续下一题；编译或行为失败仍属于正常评测结果。
- 两侧的 wall_time 均含题目读取、生成、RTL 保存和验证；Agent 还含 Skill 加载和修复。本脚本 baseline 时间与仅测生成的 `run_baseline.py` 时间口径不同。
- `logs/benchmark_results.json` 是逐题统计列表，每完成一题更新一次；终端汇总通过数和 Gain（Agent 通过数减 Baseline 通过数）。
- `logs/benchmark/problem_XXX/result.json` 包含统计字段、baseline 原始验证反馈和 agent 每轮 history。
- 同目录保存 `baseline.v`、`agent_attempt_1.v` 等每轮 RTL，以及当前 `design.v` 和最终 `final.v`。生成前发生错误时可能没有对应 RTL，具体原因查看 JSON。
- 再次运行会覆盖同名统计并清理该题此前的已知 RTL 产物；保留多次实验请先备份 `logs/benchmark` 和汇总 JSON。单题的 `logs/result.json`、`workspace` 不受批量实验影响。
- 不带 `--real-llm` 时使用现有 MockLLM，仅供流程检查：Mock 固定输出 `counter4`，不匹配 benchmark 的 `top_module`，因此预期失败，不能当作模型实验。

三道自检题覆盖同步复位、复位优先级、计数回绕/保持、移位方向/串行输入和 FSM 状态保持/转换。失败打印 FAIL 后 `$finish`；验证器通过 PASS 标记和失败标记判断结果，不只依赖进程退出码。
三道简单题及一次运行只能作为小样本观察；固定 baseline 先运行还可能包含模型冷启动耗时，不能据此直接推断整体能力或推理速度差异。

### 错误类型驱动修复：移位方向

`tools/error_parser.py` 在 Agent 验证失败后结合原题、当前 RTL 和仿真反馈进行轻量诊断。
只有基础类型为 `SIMULATION_FAIL`，题意明确左移或输入进入 LSB，RTL 存在把 `data_in` 拼在最高位的赋值，并且同一失败行显示二进制 `expected=0001 actual=1000`（或匹配位宽的同类值）时，才细分为 `SHIFT_DIRECTION_ERROR`。
规则不读取题目编号，忽略 RTL 注释；证据不充分或题意同时出现相反方向要求时保留通用分类。这是有限的启发式规则，不是通用 HDL 语义分析器。

分类命中后，`agent/repair.py` 只动态读取 `skill/shift_register.md`，使用独立的移位修复提示。该提示包含原题、当前 RTL、反馈、诊断原因及此 Skill，不携带原先的基础 Skill 文本。模型自行输出修复结果；分类器不会编辑 RTL，也不会返回参考实现。
未命中时仍使用原有通用修复提示和已加载的基础 Skill。首次生成、Baseline、模型和 testbench 均不变。

每轮 `history` 新增字段：

- `base_error_type`：验证器原始分类。
- `classified_error_type`：细分类；未命中时等于基础分类。
- `diagnosis`：包含原因和建议 Skill 的结构化诊断。
- `loaded_skills`：**本次失败后为下一轮修复实际动态读取的 Skill**，定向修复为 `["shift_register.md"]`。不包含初次生成/通用回退所用的原有基础 Skill；通过、达到重试上限或无需动态 Skill 时为空。

`error_type` 使用细分类值，编译/仿真通过标志保持验证器原值。成功后为 `NONE`，先前错误仍保存在 history 中。

检查分类和回退逻辑：`python -m unittest discover -s tests -v`。
运行真实对照实验：`python benchmark_runner.py --real-llm`。

### 后续扩展

1. 查看 `logs/result.json` 中首轮错误和第二轮 PASS，对照两份 attempt RTL 理解闭环。
2. 使用 `--real-llm` 运行已经接入的 OllamaLLM，比较真实模型与 Mock 的输出。以后接入其他模型时，实现相同的 `generate(prompt: str) -> str` 接口即可。
3. 加入新的题目及对应的独立自检 testbench，再比较单次生成和自动修复的通过率、重试次数、耗时。当前 baseline 不做验证，比较通过率时需增加独立评测步骤。
4. 之后再考虑批量评测、更多错误分类和综合检查；先保持现有接口稳定。

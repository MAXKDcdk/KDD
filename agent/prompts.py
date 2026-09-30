"""集中管理提示词，便于后续对比不同提示策略。"""


def baseline_prompt(problem: str) -> str:
    # Baseline 严格只发送原题，不添加 Skill 或其他约束。
    return problem


def generation_prompt(problem: str, skills: str) -> str:
    return f"""请根据原始题目生成可综合 Verilog/SystemVerilog。
严格匹配模块名和端口；时序逻辑使用非阻塞赋值；区分同步/异步复位及有效电平。
组合逻辑完整赋值，避免 latch；检查位宽和 signed/unsigned。
只输出 RTL，不要解释，不要 Markdown 代码围栏，不要输出 testbench。

设计规则：
{skills}

原始题目：
{problem}
"""


def repair_prompt(problem: str, rtl: str, feedback: str, skills: str) -> str:
    return f"""修复以下 RTL，以原始题目为准，针对错误做最小修改。
保持模块名和端口，遵守可综合 RTL 规则，不要修改 testbench。
先在内部对照失败时刻的 phase、clk、reset、输入、expected 和 actual 定位原因，再修改 RTL。
before_posedge_hold 表示尚未到达新的有效边沿，expected 是上一次状态对应的输出，不能提前按新输入或同步复位更新。
after_posedge_update 表示已等待非阻塞赋值完成，检查状态转换、输出对应当前状态还是下一状态、是否额外延迟一拍。
若题目要求同步复位，复位不能作为敏感列表的独立触发事件；在时钟边沿之间拉高复位必须保持当前状态。
必须区分题目要求的同步与异步复位，不要为了消除失败而改变题意。
最小修改不等于原样返回：验证失败时，应修正导致失败的具体语句，不要重复提交相同 RTL。
只输出完整的修复后 RTL，不要解释，不要 Markdown 代码围栏。

原始题目：
{problem}

当前 RTL：
{rtl}

验证器错误反馈：
{feedback}

设计规则：
{skills}
"""


def shift_repair_prompt(problem: str, rtl: str, feedback: str, skill: str, reason: str) -> str:
    # 仅给出错误证据与局部设计规则，不提供本题的完整答案。
    return f"""请根据以下证据修复移位方向错误。
Error type:
SHIFT_DIRECTION_ERROR

Diagnosis:
{reason}

Specification:
{problem}

Current RTL:
{rtl}

Simulation feedback:
{feedback}

Relevant skill:
{skill}

重新核对 specification 要求 left 还是 right、data_in 应进入 LSB 还是 MSB。
检查当前 concatenation 中输入与寄存器切片的拼接顺序，以及切片范围。
不要只调整寄存器名称或增加一级输出延迟；应修正证据所指向的方向逻辑。
不修改模块接口、复位要求和 testbench；只修改必要逻辑。
只输出完整的修复后纯 RTL，不要解释或 Markdown 代码围栏。
"""

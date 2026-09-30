"""加载基础规则并请求模型生成 RTL。"""

from pathlib import Path

from agent.prompts import generation_prompt
from model.llm import LLM


def load_skills(skill_dir: Path, problem: str) -> str:
    # 基础规则始终加载；只有状态机题目才添加 FSM 规则。
    names = ["common.md", "reset.md", "width.md"]
    if any(word in problem.lower() for word in ("fsm", "状态机", "state machine")):
        names.append("fsm.md")
    return "\n\n".join(
        f"## {name}\n{(skill_dir / name).read_text(encoding='utf-8')}"
        for name in names
    )


def generate_rtl(llm: LLM, problem: str, skills: str) -> str:
    # 不执行模型输出，直接保存为待验证的 HDL 文本。
    return llm.generate(generation_prompt(problem, skills)).strip() + "\n"

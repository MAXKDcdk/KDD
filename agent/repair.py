"""将题目、当前 RTL 和工具反馈组合成修复请求。"""

from pathlib import Path

from agent.prompts import repair_prompt, shift_repair_prompt
from model.llm import LLM


def load_repair_skills(skill_dir: Path, diagnosis: dict) -> tuple[str, list[str]]:
    # 显式白名单：只有已识别的移位方向错误才读取该文件，不遍历所有 Skill。
    if diagnosis["error_type"] == "SHIFT_DIRECTION_ERROR":
        name = "shift_register.md"
        return (skill_dir / name).read_text(encoding="utf-8"), [name]
    return "", []


def repair_rtl(llm: LLM, problem: str, rtl: str, feedback: str, skills: str,
               diagnosis: dict | None = None, relevant_skill: str = "") -> str:
    # 重试次数由主流程控制，此函数只负责一次模型调用。
    if diagnosis and diagnosis["error_type"] == "SHIFT_DIRECTION_ERROR":
        prompt = shift_repair_prompt(problem, rtl, feedback, relevant_skill, diagnosis["reason"])
    else:
        # 未分类时继续使用原有通用修复提示与基础 Skill。
        prompt = repair_prompt(problem, rtl, feedback, skills)
    return llm.generate(prompt).strip() + "\n"

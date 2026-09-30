"""最小闭环：生成、验证、读取反馈、最多修复三次。"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from agent.generator import generate_rtl, load_skills
from agent.repair import load_repair_skills, repair_rtl
from model.llm import DEFAULT_MODEL, LLM, MockLLM, OllamaLLM
from tools.verifier import verify
from tools.error_parser import classify_error

ROOT = Path(__file__).resolve().parent
MAX_RETRIES = 3


def run(llm: LLM, root: Path = ROOT, problem_dir: Path | None = None,
        output_dir: Path | None = None) -> dict:
    # attempts 是实际启动的验证次数；retries 是实际启动的修复次数。
    start = perf_counter()
    # 可选目录供批量评测复用，默认保持原有单题入口的路径与行为。
    problem_dir = problem_dir if problem_dir is not None else root / "examples"
    workspace = output_dir if output_dir is not None else root / "workspace"
    logs = output_dir if output_dir is not None else root / "logs"
    attempt_prefix = "agent_attempt" if output_dir is not None else "attempt"
    workspace.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    rtl, history, retries = "", [], 0
    last = {"passed": False, "error_type": "UNKNOWN_ERROR", "feedback": "尚未验证"}
    try:
        problem = (problem_dir / "problem.txt").read_text(encoding="utf-8")
        skills = load_skills(root / "skill", problem)
        rtl = generate_rtl(llm, problem, skills)
        for index in range(MAX_RETRIES + 1):
            (workspace / "design.v").write_text(rtl, encoding="utf-8")
            (workspace / f"{attempt_prefix}_{index + 1}.v").write_text(rtl, encoding="utf-8")
            last = verify(workspace / "design.v", problem_dir / "tb.v")
            diagnosis = classify_error(problem, rtl, last)
            # loaded_skills 记录本次失败后为下一轮修复实际动态加载的文件。
            # 初次生成和通用 fallback 仍沿用原有基础 Skill，不计入此字段。
            last.update(base_error_type=diagnosis["base_error_type"],
                        classified_error_type=diagnosis["error_type"],
                        error_type=diagnosis["error_type"], diagnosis=diagnosis, loaded_skills=[])
            entry = {"attempt": index + 1, **last}
            history.append(entry)
            print(f"Attempt {index + 1}: {'PASS' if last['passed'] else 'FAIL'} ({last['error_type']})")
            if last["passed"] or not last.get("retryable", True) or index == MAX_RETRIES:
                break
            retries += 1
            relevant_skill, loaded_names = load_repair_skills(root / "skill", diagnosis)
            entry["loaded_skills"] = loaded_names
            if loaded_names:
                print(f"Repair skills: {', '.join(loaded_names)}", flush=True)
            rtl = repair_rtl(llm, problem, rtl, last["feedback"], skills,
                             diagnosis=diagnosis, relevant_skill=relevant_skill)
    except Exception as exc:
        # 模型或输入异常也记录为 FAIL，避免丢失本次运行信息。
        last = {"passed": False, "error_type": "UNKNOWN_ERROR", "feedback": f"流程异常：{exc}"}

    # FAIL 时仍保留最后候选 RTL；文件内容不代表通过验证。
    (workspace / "final.v").write_text(rtl, encoding="utf-8")
    result = {
        "status": "PASS" if last["passed"] else "FAIL",
        "passed": last["passed"], "attempts": len(history), "retries": retries,
        "wall_time": round(perf_counter() - start, 6),
        "error_type": last["error_type"], "feedback": last["feedback"],
        "final_rtl": (workspace / "final.v").relative_to(root).as_posix(), "history": history,
    }
    (logs / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{result['status']} | attempts={result['attempts']} | retries={retries} | wall_time={result['wall_time']:.3f}s | error_type={result['error_type']}")
    if not result["passed"]:
        print(result["feedback"])
    print(f"Result saved: {logs / 'result.json'}; RTL saved: {workspace / 'final.v'}")
    return result


def main() -> int:
    # 此开关专门演示修复闭环，不影响默认正确样例。
    parser = argparse.ArgumentParser(description="最小 RTL Agent")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mock-fail-first", action="store_true", help="Mock 首次返回语法错误，随后修复")
    modes.add_argument("--real-llm", action="store_true", help="使用本地 Ollama qwen2.5-coder:7b")
    args = parser.parse_args()
    llm = OllamaLLM(DEFAULT_MODEL) if args.real_llm else MockLLM(fail_first=args.mock_fail_first)
    result = run(llm)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

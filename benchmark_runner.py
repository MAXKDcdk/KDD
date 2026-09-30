"""逐题比较单次生成与反馈修复，共用模型设置和验证器。"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from agent.prompts import baseline_prompt
from model.llm import DEFAULT_MODEL, LLM, MockLLM, OllamaLLM
from run_agent import run as run_agent
from tools.verifier import verify

ROOT = Path(__file__).resolve().parent


def save_json(path: Path, data: dict | list) -> None:
    # UTF-8 与 pathlib 保证中文、空格路径在 Windows 下正常保存。
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def run_baseline(llm: LLM, problem_dir: Path, output_dir: Path) -> dict:
    # 生成阶段只调用一次模型，仅传原题；生成结束后才进行一次独立评测。
    start = perf_counter()
    result = {"passed": False, "compile_pass": False, "simulation_pass": False,
              "error_type": "UNKNOWN_ERROR", "feedback": ""}
    try:
        problem = (problem_dir / "problem.txt").read_text(encoding="utf-8")
        rtl = llm.generate(baseline_prompt(problem))
        path = output_dir / "baseline.v"
        path.write_text(rtl, encoding="utf-8")
        result = verify(path, problem_dir / "tb.v")
    except Exception as exc:
        # 一次生成失败即结束 baseline，不重试，也不阻止本题 Agent 运行。
        result["feedback"] = f"Baseline 异常：{exc}"
    result["wall_time"] = round(perf_counter() - start, 6)
    return result


def run_benchmark(real_llm: bool, model: str = DEFAULT_MODEL, root: Path = ROOT) -> list:
    # 排序后自动遍历题目目录，后续新增 problem_004 无需修改循环。
    problems = sorted(path for path in (root / "benchmark").glob("problem_*") if path.is_dir())
    if not problems:
        raise RuntimeError(f"未找到题目目录：{root / 'benchmark'}")
    results = []
    for problem_dir in problems:
        print(f"\nRunning {problem_dir.name} ...", flush=True)
        output_dir = root / "logs/benchmark" / problem_dir.name
        baseline = {"passed": False, "compile_pass": False, "simulation_pass": False,
                    "wall_time": 0.0, "error_type": "UNKNOWN_ERROR", "feedback": "未运行"}
        agent = {"passed": False, "attempts": 0, "retries": 0, "wall_time": 0.0,
                 "error_type": "UNKNOWN_ERROR", "feedback": "未运行", "history": []}
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            # 仅清理本脚本已知产物，防止本次失败时误把上轮 RTL 当成当前产物。
            for path in list(output_dir.glob("agent_attempt_*.v")) + [
                output_dir / name for name in ("baseline.v", "design.v", "final.v", "result.json")
            ]:
                path.unlink(missing_ok=True)
            # 两侧各自创建相同配置的模型，避免 Mock 状态或后续适配器会话相互污染。
            baseline_llm = OllamaLLM(model) if real_llm else MockLLM()
            agent_llm = OllamaLLM(model) if real_llm else MockLLM()
            baseline = run_baseline(baseline_llm, problem_dir, output_dir)
            agent = run_agent(agent_llm, root=root, problem_dir=problem_dir, output_dir=output_dir)
        except Exception as exc:
            # 单题目录、文件或其他异常不应中断整个批次。
            agent["feedback"] = f"本题执行异常：{exc}"
            print(agent["feedback"], flush=True)
        row = {
            "problem_id": problem_dir.name,
            "baseline_pass": baseline["passed"],
            "baseline_compile_pass": baseline["compile_pass"],
            "baseline_simulation_pass": baseline["simulation_pass"],
            "baseline_wall_time": baseline["wall_time"],
            "agent_pass": agent["passed"], "agent_attempts": agent["attempts"],
            "agent_retries": agent["retries"], "agent_wall_time": agent["wall_time"],
            "agent_error_type": agent["error_type"],
            "model": model if real_llm else "MockLLM",
        }
        results.append(row)
        try:
            # 逐题明细包含每轮原始反馈，汇总文件保留用户要求的统计列。
            save_json(output_dir / "result.json", {**row, "baseline": baseline, "agent": agent})
        except OSError as exc:
            print(f"本题明细无法保存：{exc}", flush=True)
        # 每完成一题就落盘，长时间评测中也能查看已完成部分。
        save_json(root / "logs/benchmark_results.json", results)
    print("\n================================\nRTL Agent Benchmark\n================================")
    for row in results:
        print(f"\n{row['problem_id']}\nBaseline: {'PASS' if row['baseline_pass'] else 'FAIL'}"
              f"\nAgent:    {'PASS' if row['agent_pass'] else 'FAIL'}\nAttempts: {row['agent_attempts']}")
    baseline_count = sum(row["baseline_pass"] for row in results)
    agent_count = sum(row["agent_pass"] for row in results)
    print(f"\n--------------------------------\nBaseline: {baseline_count} / {len(results)}"
          f"\nAgent:    {agent_count} / {len(results)}\nGain:     {agent_count - baseline_count:+d}")
    return results


def main() -> None:
    # 默认 Mock 只检查批量流程；其内置 counter4 与本题接口不同，预期验证失败。
    parser = argparse.ArgumentParser(description="RTL Agent 批量对照实验")
    parser.add_argument("--real-llm", action="store_true", help="使用真实本地 Ollama 模型")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Baseline 和 Agent 共用的模型名")
    args = parser.parse_args()
    run_benchmark(args.real_llm, args.model)


if __name__ == "__main__":
    main()

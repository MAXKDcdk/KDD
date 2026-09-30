"""单次生成基线：不加载规则、不验证、不修复。"""

import argparse
import json
from pathlib import Path
from time import perf_counter

from agent.prompts import baseline_prompt
from model.llm import DEFAULT_MODEL, MockLLM, OllamaLLM

ROOT = Path(__file__).resolve().parent


def main() -> None:
    # 和 Agent 共用同一个真实模型名称，默认继续使用 Mock。
    parser = argparse.ArgumentParser(description="RTL 单次生成基线")
    parser.add_argument("--real-llm", action="store_true", help="使用本地 Ollama qwen2.5-coder:7b")
    args = parser.parse_args()
    # 以脚本位置定位文件，从其他工作目录启动也能找到题目。
    start = perf_counter()
    problem = (ROOT / "examples/problem.txt").read_text(encoding="utf-8")
    llm = OllamaLLM(DEFAULT_MODEL) if args.real_llm else MockLLM()
    try:
        rtl = llm.generate(baseline_prompt(problem))
    except RuntimeError as exc:
        # 模型连接或推理失败时显示中文原因，并返回非零退出码。
        raise SystemExit(f"Baseline 生成失败：{exc}") from None
    (ROOT / "workspace").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "workspace/baseline.v").write_text(rtl, encoding="utf-8")
    result = {"status": "NOT_VERIFIED", "attempts": 1, "wall_time": round(perf_counter() - start, 6)}
    (ROOT / "logs/baseline.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Baseline saved: workspace/baseline.v | NOT_VERIFIED | wall_time={result['wall_time']:.3f}s")


if __name__ == "__main__":
    main()

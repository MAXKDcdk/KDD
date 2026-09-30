"""使用 Icarus Verilog 编译并运行自检 testbench。"""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def verify(design_path: Path, tb_path: Path, timeout: float = 10.0) -> dict:
    # 额外记录原始输出，既便于修复，也便于回溯每次验证。
    result = {
        "compile_pass": False, "simulation_pass": False, "passed": False,
        "error_type": "UNKNOWN_ERROR", "feedback": "",
        "compile_stdout": "", "compile_stderr": "",
        "simulation_stdout": "", "simulation_stderr": "",
        "retryable": True,
    }
    compiler, runtime = shutil.which("iverilog"), shutil.which("vvp")
    if not compiler or not runtime:
        result["feedback"] = (
            "未找到 Icarus Verilog 工具 iverilog / vvp。请安装并将 bin 目录"
            "（例如 C:\\iverilog\\bin）加入 PATH，重启 VS Code 后运行 "
            "iverilog -V 和 vvp -V 检查。环境问题无法通过修改 RTL 修复。"
        )
        result["retryable"] = False
        return result

    stage = "compile"
    try:
        # 每次使用独立临时目录，避免误运行上一次编译产物。
        # 相对 ASCII 文件名也能兼容部分 Windows 工具对中文路径的限制。
        with tempfile.TemporaryDirectory(prefix="rtl_verify_") as temp:
            temp_path = Path(temp)
            shutil.copyfile(design_path, temp_path / "design.v")
            shutil.copyfile(tb_path, temp_path / "tb.v")
            commands = [
                ("compile", [compiler, "-g2012", "-s", "tb", "-o", "sim.vvp", "design.v", "tb.v"]),
                ("simulation", [runtime, "sim.vvp"]),
            ]
            for stage, command in commands:
                # 参数列表配合 shell=False，Windows 空格路径无需手动加引号。
                completed = subprocess.run(
                    command, cwd=temp, capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=timeout, shell=False,
                )
                result[f"{stage}_stdout"] = completed.stdout
                result[f"{stage}_stderr"] = completed.stderr
                output = completed.stdout + "\n" + completed.stderr
                result["feedback"] = f"{stage}, exit_code={completed.returncode}\n{output}"
                if stage == "compile":
                    if completed.returncode != 0:
                        result["error_type"] = (
                            "SYNTAX_ERROR" if "syntax error" in output.lower()
                            else "COMPILE_ERROR"
                        )
                        return result
                    result["compile_pass"] = True
                else:
                    # 退出码为零不足以代表通过，必须有独立的 PASS 行且无失败标记。
                    has_pass = any(line.strip() == "PASS" for line in completed.stdout.splitlines())
                    has_fail = re.search(r"\b(FAIL|FATAL|ERROR)\b", output, re.IGNORECASE)
                    if completed.returncode != 0 or not has_pass or has_fail:
                        result["error_type"] = "SIMULATION_FAIL"
                        if not has_pass:
                            result["feedback"] += "\n未收到 testbench 的独立 PASS 行。"
                        return result
                    result.update(simulation_pass=True, passed=True, error_type="NONE")
    except subprocess.TimeoutExpired as exc:
        # 超时也作为反馈；保留超时前已产生的标准输出与错误输出。
        for key, value in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            result[f"{stage}_{key}"] = (
                value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""
            )
        result["error_type"] = "SIMULATION_FAIL" if stage == "simulation" else "COMPILE_ERROR"
        result["feedback"] = (
            f"{stage} 超过 {timeout} 秒，可能存在不终止的仿真或组合循环。\n"
            + result[f"{stage}_stdout"] + result[f"{stage}_stderr"]
        )
    except OSError as exc:
        result.update(error_type="UNKNOWN_ERROR", feedback=f"工具或文件访问失败：{exc}", retryable=False)
    return result

"""统一模型接口；Mock 只演示示例计数器，不具备自然语言理解能力。"""

import json
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_MODEL = "qwen2.5-coder:7b"


class LLM(Protocol):
    # 真实模型只需实现相同方法，即可传给 Generator 和 Repair。
    def generate(self, prompt: str) -> str:
        ...


class OllamaLLM:
    """通过本地 Ollama HTTP API 生成 RTL，不依赖第三方 Python 包。"""

    def __init__(self, model: str = DEFAULT_MODEL, timeout: float = 180.0):
        self.model = model
        self.timeout = timeout
        self.url = "http://localhost:11434/api/generate"

    def generate(self, prompt: str) -> str:
        # 关闭流式响应，使用低温度；两个入口共享相同模型与采样设置。
        payload = {
            "model": self.model, "prompt": prompt, "stream": False,
            "options": {"temperature": 0.0},
        }
        request = Request(
            self.url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code == 404 and "model" in detail.lower():
                raise RuntimeError(
                    f"Ollama 模型 {self.model} 不存在，请先运行：ollama pull {self.model}"
                ) from exc
            raise RuntimeError(f"Ollama 请求失败（HTTP {exc.code}）：{detail}") from exc
        except TimeoutError as exc:
            raise RuntimeError(f"Ollama 请求超时（{self.timeout:g} 秒），请检查模型加载和本机推理速度。") from exc
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise RuntimeError(f"Ollama 请求超时（{self.timeout:g} 秒），请稍后重试。") from exc
            raise RuntimeError(
                f"无法连接本地 Ollama（{self.url}）。请启动 Ollama 应用或运行 ollama serve，"
                f"并检查 11434 端口。详细信息：{exc.reason}"
            ) from exc
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError("Ollama 返回了无效的 JSON 响应。") from exc

        if not isinstance(data, dict):
            raise RuntimeError("Ollama 响应格式错误：预期 JSON 对象。")
        if data.get("error"):
            detail = str(data["error"])
            if "model" in detail.lower() and "not found" in detail.lower():
                raise RuntimeError(f"Ollama 模型 {self.model} 不存在，请先运行：ollama pull {self.model}")
            raise RuntimeError(f"Ollama 生成失败：{detail}")
        rtl = data.get("response")
        if not isinstance(rtl, str) or not rtl.strip():
            raise RuntimeError("Ollama 未返回有效的 response 文本，无法生成 RTL。")

        # 提取 Verilog/SystemVerilog 或无语言标签的代码块，去掉外围解释。
        blocks = re.findall(
            r"```(?:verilog|systemverilog)?[ \t]*\r?\n(.*?)```",
            rtl, flags=re.IGNORECASE | re.DOTALL,
        )
        rtl = "\n\n".join(block.strip() for block in blocks) if blocks else rtl.strip()
        if not rtl:
            raise RuntimeError("Ollama 返回的 RTL 代码块为空。")
        return rtl


class MockLLM:
    """默认输出正确 RTL；可让首次输出包含语法错误以演示修复。"""

    def __init__(self, fail_first: bool = False):
        self.fail_first = fail_first
        self.calls = 0

    def generate(self, prompt: str) -> str:
        # Mock 不解析提示词；第二次及以后始终返回固定的正确实现。
        self.calls += 1
        rtl = """module counter4 (
    input wire clk,
    input wire reset,
    input wire enable,
    output reg [3:0] count
);
    always @(posedge clk) begin
        if (reset)
            count <= 4'd0;
        else if (enable)
            count <= count + 4'd1;
    end
endmodule
"""
        if self.fail_first and self.calls == 1:
            return rtl.replace("count <= count + 4'd1;", "count <= count + 4'd1")
        return rtl

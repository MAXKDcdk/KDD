"""保守地结合题目、候选 RTL 和仿真证据细分错误，不生成或修改 RTL。"""

import re


def classify_error(problem: str, rtl: str, verification: dict) -> dict:
    # 不认识的错误保持原分类，不能仅凭题目名称或某个关键字下结论。
    base = verification["error_type"]
    result = {"base_error_type": base, "error_type": base,
              "reason": "未匹配到有充分证据的细分类规则。", "suggested_skill": None}
    if base != "SIMULATION_FAIL":
        return result

    spec = problem.lower()
    left = re.search(r"左移|(?:shift(?:s|ing)?\s+left|left[- ]shift)", spec)
    lsb = re.search(r"data_in[^\n.;。；]{0,60}(?:最低位|\blsb\b|least significant bit)", spec)
    # 明确出现反方向要求时保守回退，避免把混合方向题误判成单向移位。
    right = re.search(r"右移|(?:shift(?:s|ing)?\s+right|right[- ]shift)", spec)
    msb = re.search(r"data_in[^\n.;。；]{0,60}(?:进入|enter\w*|into)[^\n.;。；]{0,20}(?:最高位|\bmsb\b)", spec)
    if not (left or lsb) or right or msb:
        return result

    # 去掉注释，避免把注释里的错误示例当成实际执行的赋值。
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", rtl, flags=re.DOTALL)
    assignments = re.finditer(
        r"\b(\w+)\s*(?:<=|=)\s*\{\s*data_in\s*,\s*(\w+)\s*"
        r"\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*\}\s*;", code,
    )
    feedback = verification.get("simulation_stdout") or verification.get("feedback", "")
    for assignment in assignments:
        # 拼接最高位为 data_in；同时覆盖 [3:1] 与错误保留低位的 [2:0]。
        # 按切片位数加一个串行输入位推导宽度，不写死为 4 位。
        high, low = int(assignment.group(3)), int(assignment.group(4))
        if high < low:
            continue
        width = high - low + 2
        if width < 2:
            continue
        for line in feedback.splitlines():
            # 只接受同一失败行中的完整二进制值，避免混用两次采样的数值。
            if not re.search(r"\bFAIL\b", line, re.IGNORECASE):
                continue
            values = re.search(r"\bexpected=([01]+)\b.*?\bactual=([01]+)\b", line)
            if not values:
                continue
            expected, actual = values.groups()
            if (len(expected) == len(actual) == width
                    and expected == "0" * (width - 1) + "1"
                    and actual == "1" + "0" * (width - 1)):
                result.update(
                    error_type="SHIFT_DIRECTION_ERROR", suggested_skill="shift_register",
                    reason=(f"题目明确要求左移或 data_in 进入 LSB；当前赋值 {assignment.group(0)} "
                            f"把 data_in 放在拼接最高位；同次失败采样 expected={expected}、"
                            f"actual={actual}，与方向相反的症状吻合。"),
                )
                return result
    return result

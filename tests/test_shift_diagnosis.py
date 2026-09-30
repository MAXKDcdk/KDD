"""验证细分类的证据门槛、定向 Skill 和通用回退，不调用真实模型。"""

import sys
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.repair import load_repair_skills, repair_rtl
from tools.error_parser import classify_error


class ShiftDiagnosisTests(unittest.TestCase):
    def setUp(self):
        # 使用独立题意文本，不传入任何 problem_id。
        self.spec = "4 位寄存器每拍左移，data_in 进入最低位。"
        self.rtl = "always @(posedge clk) data_out <= {data_in, data_out[3:1]};"
        self.feedback = "FAIL: time_ns=86 data_in=1 expected=0001 actual=1000"
        self.verification = {"error_type": "SIMULATION_FAIL", "simulation_stdout": self.feedback}

    def test_positive_evidence(self):
        for spec in (self.spec, "shift left", "data_in enters LSB"):
            result = classify_error(spec, self.rtl, self.verification)
            self.assertEqual(result["error_type"], "SHIFT_DIRECTION_ERROR")
            self.assertEqual(result["base_error_type"], "SIMULATION_FAIL")
            self.assertEqual(result["suggested_skill"], "shift_register")

    def test_fallback_when_evidence_missing(self):
        # 正确方向、反向题意、注释示例、不同失败数值都不能触发该规则。
        cases = [
            ("右移，data_in 进入 MSB", self.rtl, self.verification),
            ("设计一个计数器", self.rtl, self.verification),
            (self.spec, "data_out <= {data_out[2:0], data_in};", self.verification),
            (self.spec, "// " + self.rtl, self.verification),
            (self.spec, "/* " + self.rtl + " */", self.verification),
            (self.spec, self.rtl, {"error_type": "COMPILE_ERROR", "feedback": self.feedback}),
            (self.spec, self.rtl, {"error_type": "SIMULATION_FAIL", "feedback": "FAIL: expected=0010 actual=1000"}),
            (self.spec, self.rtl, {"error_type": "SIMULATION_FAIL", "feedback": "FAIL: expected=0001\nactual=1000"}),
        ]
        for spec, rtl, verification in cases:
            with self.subTest(spec=spec, rtl=rtl, verification=verification):
                self.assertEqual(classify_error(spec, rtl, verification)["error_type"], verification["error_type"])

    def test_internal_register_and_width(self):
        # 支持模型使用内部寄存器或其他常量位宽，但宽度证据必须一致。
        rtl = "shift_reg <= { data_in, shift_reg[7 : 1] };"
        verification = {"error_type": "SIMULATION_FAIL", "feedback": "FAIL: expected=00000001 actual=10000000"}
        self.assertEqual(classify_error(self.spec, rtl, verification)["error_type"], "SHIFT_DIRECTION_ERROR")
        self.assertEqual(classify_error(self.spec, rtl, self.verification)["error_type"], "SIMULATION_FAIL")

    def test_msb_input_with_wrong_low_slice(self):
        # 实验中出现的变体：切片不执行右移，但串行输入同样错误地进入 MSB。
        rtl = self.rtl.replace("[3:1]", "[2:0]")
        result = classify_error(self.spec, rtl, self.verification)
        self.assertEqual(result["error_type"], "SHIFT_DIRECTION_ERROR")

    def test_only_relevant_skill_and_specific_prompt(self):
        diagnosis = classify_error(self.spec, self.rtl, self.verification)
        with patch.object(Path, "read_text", return_value="SHIFT_SKILL_ONLY") as read:
            skill, names = load_repair_skills(ROOT / "skill", diagnosis)
            read.assert_called_once_with(encoding="utf-8")
        self.assertEqual(names, ["shift_register.md"])
        with patch("model.llm.MockLLM.generate", return_value="model output") as generate:
            from model.llm import MockLLM
            repair_rtl(MockLLM(), self.spec, self.rtl, self.feedback, "GENERIC_SKILLS",
                       diagnosis=diagnosis, relevant_skill=skill)
            prompt = generate.call_args.args[0]
            for text in (self.spec, self.rtl, self.feedback, "SHIFT_DIRECTION_ERROR", "SHIFT_SKILL_ONLY"):
                self.assertIn(text, prompt)
            self.assertNotIn("GENERIC_SKILLS", prompt)

    def test_generic_fallback_reads_no_extra_skill(self):
        diagnosis = {"error_type": "SIMULATION_FAIL"}
        with patch.object(Path, "read_text") as read:
            self.assertEqual(load_repair_skills(ROOT / "skill", diagnosis), ("", []))
            read.assert_not_called()
        with patch("model.llm.MockLLM.generate", return_value="model output") as generate:
            from model.llm import MockLLM
            repair_rtl(MockLLM(), self.spec, self.rtl, self.feedback, "GENERIC_SKILLS", diagnosis)
            self.assertIn("GENERIC_SKILLS", generate.call_args.args[0])
            self.assertNotIn("Relevant skill:", generate.call_args.args[0])


if __name__ == "__main__":
    unittest.main()

"""逗号回归：语义标点、停顿边界和用户句尾选项必须共同生效。"""

import unittest
from unittest.mock import patch

from openlocalasr.processing.punctuator import apply_trailing, punctuate


class PunctuationTests(unittest.TestCase):
    def test_continue_replaces_model_period_instead_of_stopping_each_segment(self):
        self.assertEqual(apply_trailing("准备好了。", "continue"), "准备好了，")
        self.assertEqual(apply_trailing("准备好了，", "continue"), "准备好了，")
        self.assertEqual(apply_trailing("可以了吗？", "continue"), "可以了吗？")
        self.assertEqual(apply_trailing("接着说", "continue", "none"), "接着说，")

    def test_end_and_disabled_sentence_mark(self):
        self.assertEqual(apply_trailing("第一步，第二步，", "end"), "第一步，第二步。")
        self.assertEqual(apply_trailing("第一步，第二步。", "end", "none"), "第一步，第二步")
        self.assertEqual(apply_trailing("是否准备好了，", "end"), "是否准备好了？")
        self.assertEqual(apply_trailing("", "end"), "")

    @patch(
        "openlocalasr.processing.punctuator.funasr_punctuation.punctuate",
        return_value="先准备服务器，再下载模型。最后启动程序。",
    )
    def test_neural_internal_commas_survive_boundary_processing(self, model):
        result = punctuate("先准备服务器再下载模型最后启动程序", "continue")
        self.assertEqual(result["engine"], "funasr-ct")
        self.assertEqual(result["text"], "先准备服务器，再下载模型，最后启动程序，")
        result = punctuate("原文", "end", soften_inner_period=False)
        self.assertEqual(result["text"], "先准备服务器，再下载模型。最后启动程序。")

    @patch("openlocalasr.processing.punctuator.funasr_punctuation.punctuate", return_value=None)
    @patch("openlocalasr.processing.punctuator._dispatch_model", return_value=None)
    def test_explicit_rule_and_missing_model_fallback(self, legacy, neural):
        self.assertEqual(punctuate("第一步完成。", "continue", "rule")["text"], "第一步完成，")
        neural.assert_not_called()
        result = punctuate("现在继续", "continue")
        self.assertEqual(result, {"text": "现在继续，", "engine": "rule"})

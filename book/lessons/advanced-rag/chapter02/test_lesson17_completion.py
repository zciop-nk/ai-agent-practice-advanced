import unittest
from unittest.mock import patch
from langchain_core.messages import AIMessage
from lesson17_lab import Answer
from lesson17_completion import to_ai_message, factual, measure, ready

class CompletionTests(unittest.TestCase):
    def test_message(self):
        self.assertEqual(to_ai_message(AIMessage(content="8개")).content,"8개")
    def test_dict(self):
        self.assertEqual(to_ai_message({"output":[{"type":"text","text":"8"},{"type":"text","text":"개"}]}).content,"8개")
    def test_bad_str(self):
        with self.assertRaises(ValueError): to_ai_message("8개")
    def test_bad_block(self):
        with self.assertRaises(ValueError): to_ai_message({"output":[{"type":"image","text":"8개"}]})
    def test_empty(self):
        with self.assertRaises(ValueError): to_ai_message({"output":[]})
    def test_exact(self):
        self.assertTrue(factual(Answer(answer="8개",sources=["FALL-01"],abstained=False)))
    def test_equivalent(self):
        self.assertTrue(factual(Answer(answer="안전대 실제 수량은 8개입니다.",sources=["FALL-01"],abstained=False)))
    def test_negative(self):
        for a in ("18개","8개가 아닙니다","8개가 아니라 10개입니다.","8명","99개"):
            self.assertFalse(factual(Answer(answer=a,sources=["FALL-01"],abstained=False)))
    def test_wrong_source(self):
        self.assertFalse(factual(Answer(answer="8개",sources=["UNKNOWN"],abstained=False)))
    def test_missing_settings(self):
        with patch.dict("os.environ",{},clear=True):
            self.assertFalse(ready("live"))
            self.assertFalse(ready("trace"))
    def test_measure(self):
        result=measure(delay_ms=0,repeat=2,warmup=1)
        self.assertEqual(set(result),{"invoke","batch(c=2)","async","stream"})
        self.assertTrue(all(v["match"] for v in result.values()))
if __name__=="__main__":
    unittest.main()

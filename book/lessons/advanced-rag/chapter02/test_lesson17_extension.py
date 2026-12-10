"""B1–B4 regression checks. No real model calls or external trace sends."""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from lesson17_extension import (
    Answer, EVIDENCE, QUESTION, PERSONAL_PROJECT, check_observed_answer,
    evaluate_quantity_answer, get_project_settings, get_tracing_settings,
    live, measure, offline, preflight, report_evaluation, run_fixture,
    synthetic_factual_check, trace, trace_preflight, validate_sources,
)


def answer(text="8개", sources=None, abstained=False):
    return Answer(answer=text, sources=["FALL-01"] if sources is None else sources,
                  abstained=abstained)


LIVE_ENV = {"OPENAI_API_KEY": "fake-openai", "CHAT_MODEL": "test-model"}
TRACE_ENV = {"LANGSMITH_API_KEY": "fake-smith", "LANGSMITH_TRACING": "true",
             "LANGSMITH_PROJECT": PERSONAL_PROJECT}


class ExtensionTests(unittest.TestCase):
    def test_fixture_answer(self):
        result = run_fixture(QUESTION, EVIDENCE)
        self.assertEqual((result.answer, result.sources, result.abstained),
                         ("8개", ["FALL-01"], False))

    def test_unknown_source(self):
        with self.assertRaisesRegex(ValueError, "UNKNOWN_SOURCE_REJECTED"):
            validate_sources(answer(sources=["UNKNOWN"]), EVIDENCE)

    def test_empty_evidence(self):
        result = run_fixture(QUESTION, [])
        self.assertTrue(result.abstained)
        self.assertEqual(result.sources, [])

    def test_schema_not_truth(self):
        result = validate_sources(answer("99개"), EVIDENCE)
        self.assertNotEqual(result.answer, "8개")
        self.assertFalse(synthetic_factual_check(result))

    def test_changed_evidence_id(self):
        evidence = [{"id": "FALL-02", "text": "합성 수량 8개"}]
        self.assertEqual(run_fixture(QUESTION, evidence).sources, ["FALL-02"])

    def test_unrelated_question_abstains(self):
        self.assertTrue(run_fixture("날씨", EVIDENCE).abstained)

    def test_duplicate_source(self):
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SOURCE_REJECTED"):
            validate_sources(answer(sources=["FALL-01", "FALL-01"]), EVIDENCE)

    def test_source_and_abstention_consistency(self):
        for value in (answer(sources=[]), answer(abstained=True)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_sources(value, EVIDENCE)

    def test_quantity_valid_variants(self):
        for text in ("8개", "8개입니다.", "안전대 실제 수량은 8개입니다.",
                     "안전대의 실제 수량은 8 개이다.", "안전대는 8개입니다.",
                     " 8개 ", "８개", "총 8개예요.", "실제 수량이 8개다."):
            with self.subTest(text=text):
                self.assertTrue(synthetic_factual_check(answer(text)))

    def test_quantity_invalid_variants(self):
        for text in ("99개", "18개", "8개가 아니다", "8개가 아니라 10개",
                     "8개 또는 10개", "약 8개", "8명", "8.0개", "-8개", "8개 미만",
                     "안전대 필요 수량은 8개입니다.", "8개인지 모름", "10개 중 8개",
                     "8개입니다. 그러나 실제로는 10개", "", "안전모는 8개입니다."):
            with self.subTest(text=text):
                self.assertFalse(synthetic_factual_check(answer(text)))

    def test_quantity_source_and_abstention(self):
        for value in (answer(sources=["UNKNOWN"]), answer(sources=["FALL-01", "UNKNOWN"]),
                      answer(sources=["FALL-01", "FALL-01"]),
                      answer(sources=[], abstained=True), answer(abstained=True)):
            with self.subTest(value=value):
                self.assertFalse(synthetic_factual_check(value))

    def test_raw_vs_normalized(self):
        value = answer("안전대 실제 수량은 8개입니다.")
        e = evaluate_quantity_answer(value.answer)
        self.assertFalse(e["exact_match"])
        self.assertTrue(e["normalized_match"])
        self.assertEqual(e["normalized_answer"], "8개")
        with redirect_stdout(io.StringIO()) as output:
            self.assertTrue(report_evaluation(value))
        self.assertIn("Raw exact match (reference only): False", output.getvalue())

    def test_replay(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check_observed_answer(), 0)
        self.assertIn("REPLAY: PASS", output.getvalue())

    def test_offline_cli_contract(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(offline(), 0)
        self.assertIn("UNKNOWN_SOURCE_REJECTED", output.getvalue())

    def test_preflight_process_precedence_and_no_key_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("OPENAI_API_KEY=file-secret\nCHAT_MODEL=test-model\nLANGSMITH_TRACING=false\n",
                            encoding="utf-8")
            with patch.dict(os.environ, {"OPENAI_API_KEY": "process-secret"}, clear=True):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertTrue(preflight(path))
                self.assertEqual(os.environ["OPENAI_API_KEY"], "process-secret")
                self.assertNotIn("process-secret", output.getvalue())
                self.assertNotIn("file-secret", output.getvalue())

    def test_tracing_requires_key(self):
        with patch.dict(os.environ, {**LIVE_ENV, "LANGSMITH_TRACING": "true"}, clear=True):
            with redirect_stdout(io.StringIO()):
                self.assertFalse(preflight())

    def test_reject_unapproved_endpoint(self):
        for variable, value in (("LANGSMITH_ENDPOINT", "https://example.invalid"),
                                ("LANGCHAIN_ENDPOINT", "https://example.invalid"),
                                ("LANGSMITH_RUNS_ENDPOINTS", '{"https://example.invalid":"fake"}')):
            with self.subTest(variable=variable), patch.dict(
                    os.environ, {**LIVE_ENV, **TRACE_ENV, variable: value}, clear=True):
                with redirect_stdout(io.StringIO()):
                    self.assertFalse(preflight())
                    self.assertFalse(trace_preflight())

    def test_approved_endpoints(self):
        for endpoint in ("https://api.smith.langchain.com/", "https://eu.api.smith.langchain.com",
                         "https://apac.api.smith.langchain.com"):
            with self.subTest(endpoint=endpoint), patch.dict(
                    os.environ, {**LIVE_ENV, **TRACE_ENV, "LANGSMITH_ENDPOINT": endpoint}, clear=True):
                with redirect_stdout(io.StringIO()):
                    self.assertTrue(preflight())
                    self.assertTrue(trace_preflight())

    def test_conflicting_tracing_and_project(self):
        for extra in ({"LANGCHAIN_TRACING_V2": "false"}, {"LANGSMITH_TRACING": "bad"},
                      {"LANGSMITH_PROJECT": "default"}, {"LANGCHAIN_PROJECT": "other"}):
            with self.subTest(extra=extra), patch.dict(
                    os.environ, {**LIVE_ENV, **TRACE_ENV, **extra}, clear=True):
                with redirect_stdout(io.StringIO()):
                    self.assertFalse(preflight())
                    self.assertFalse(trace_preflight())

    def test_trace_only_needs_no_openai(self):
        with patch.dict(os.environ, TRACE_ENV, clear=True):
            with redirect_stdout(io.StringIO()):
                self.assertTrue(trace_preflight())
                self.assertFalse(preflight())

    def test_missing_project_uses_personal(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_project_settings(), (PERSONAL_PROJECT, True))
            self.assertEqual(get_tracing_settings(), (False, True))

    def test_live_requires_approval(self):
        with patch("lesson17_extension.preflight") as check, redirect_stdout(io.StringIO()):
            self.assertEqual(live(), 2)
            check.assert_not_called()

    def test_trace_requires_approval(self):
        with patch("lesson17_extension.trace_preflight") as check, redirect_stdout(io.StringIO()):
            self.assertEqual(trace(), 2)
            check.assert_not_called()

    def test_measure(self):
        result = measure(delay_ms=0, repeat=2, warmup=1)
        self.assertEqual(set(result["modes"]), {"invoke x3", "batch(c=2)", "async x3"})
        self.assertTrue(all(v["match"] for v in result["modes"].values()))
        self.assertTrue(result["stream"]["match"])

    def test_measure_invalid_arguments(self):
        for args in ((-1, 1, 0), (float("nan"), 1, 0), (0, 0, 0), (0, 1, -1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                measure(*args)


if __name__ == "__main__":
    unittest.main()

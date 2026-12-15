from scripts.eval_v7_answers import evaluate,CASES

def test_separate_answer_fixture_reports_each_case_without_claiming_live_accuracy():
    report=evaluate()
    assert set(report["strategies"])=={"baseline","hybrid"}
    for result in report["strategies"].values():
        assert result["cases"]==len(CASES)==6
        assert 0<=result["passed"]<=result["cases"]
        assert all("rubric_pass" in row and "status_match" in row for row in result["results"])

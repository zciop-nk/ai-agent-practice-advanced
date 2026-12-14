
import io
import json
from unittest.mock import Mock
import pytest
from scripts.eval_v6_challenge import run as challenge,symptoms,CASES
from scripts.v6_local_benchmark import run,compare,load_cases

def test_challenge_labels_and_diagnostics():
    r=challenge()
    assert r["case_count"]==len(CASES)==16
    assert len(r["policies"])==5
    for p in r["policies"].values():
        assert len(p["cases"])==16
        assert all("diagnostic_symptoms" in c for c in p["cases"])
    assert symptoms({"metrics":{"hit":None,"returned_any":True}})==["NEGATIVE_RETRIEVAL_RETURN"]

class Response(io.BytesIO):
    status=200

def test_local_report_redacts_content_and_does_not_retry():
    body={"mode":"LIVE","answer_status":"ANSWER","answer":"private answer [출처: private-id]",
          "sources":[{"id":"private-id","source":"private file"}],"cited_source_ids":["private-id"],
          "usage":{"embedding_calls":1,"llm_calls":1}}
    opener=Mock()
    opener.open.return_value=Response(json.dumps(body).encode())
    cases=[{"id":"test","question":"private question","expected_status":"ANSWER"}]
    result=run(cases,live=True,token="private-token",opener=opener)
    text=json.dumps(result)
    assert "private" not in text
    assert result["results"][0]["citations_valid"] is True
    assert result["results"][0]["expected_match"] is True
    opener.open.assert_called_once()
    assert opener.open.call_args.args[0].full_url=="http://127.0.0.1:8000/api/query"
    assert compare(result,result)["test"]["delta_ms"]==0

def test_missing_token_and_budget_refused_before_network():
    opener=Mock()
    with pytest.raises(ValueError):run(load_cases(None),live=True,opener=opener)
    with pytest.raises(ValueError):run(load_cases(None),repeat=4,opener=opener)
    opener.open.assert_not_called()

def test_invalid_casefile(tmp_path):
    p=tmp_path/"case.json"
    p.write_text('[{"id":"test","question":"ok"},{"id":"test","question":"ok"}]')
    with pytest.raises(ValueError):load_cases(p)

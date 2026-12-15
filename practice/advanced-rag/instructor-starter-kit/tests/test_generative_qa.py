from scripts.eval_generative_qa import budget_context,parse,assess,evaluate,prompt

def rows():
    return [{"id":"a","number":1,"source":"a","content":"서울은 대한민국의 수도이다. " * 50},
            {"id":"b","number":2,"source":"b","content":"부산은 항구 도시이다. " * 50}]

def test_budget_context_keeps_source_ids_literal_and_exact_cap():
    original=rows()
    count=lambda q,rs:len(q)+sum(len(r["content"]) for r in rs)+50
    result=budget_context("서울 수도",original,count,limit=500)
    assert len(result)==2 and [r["number"] for r in result]==[1,2]
    assert all(r["content"] in o["content"] for r,o in zip(result,original))
    assert count("서울 수도",result)<=500

def test_generation_parser_fails_closed():
    assert parse("1|서울",rows())=={"status":"ANSWER","answer":"서울","source":"a"}
    assert parse("0|",rows())=={"status":"ABSTAIN"}
    assert parse("2|서울",rows())=={"status":"UNSUPPORTED"}
    assert parse("1|서울\n추가 설명",rows())=={"status":"FORMAT_INVALID"}
    assert parse("1|서울",rows(),truncated=True)=={"status":"TRUNCATED"}

def test_gold_and_oracle_label_never_in_prompt():
    p=prompt("질문",rows())
    assert "negative" not in str(p) and "gold" not in str(p)
    item=assess({"id":"x","negative":False,"source":"b","gold":["서울"],"retrieval_ms":1},rows(),
                parse("1|서울",rows()),input_tokens=100,output_tokens=5,elapsed=2)
    assert not item["grounded_exact"] and item["grounded_char_f1"]==0

def test_end_to_end_mock_positive_negative_token_measurement():
    class Generator:
        def count(self,q,rs):return 50+len(q)+sum(len(r["content"]) for r in rs)
        def generate(self,requests):
            return [("1|서울" if q=="서울" else "0|",self.count(q,rs),5,False,1) for q,rs in requests]
    evidence=[{"id":"a","number":1,"source":"a","content":"서울은 수도이다."}]
    cases=[{"id":"p","question":"서울","negative":False,"source":"a","gold":["서울"],"rows":evidence,"retrieval_ms":1},
           {"id":"n","question":"다른 질문","negative":True,"source":"a","gold":[],"rows":evidence,"retrieval_ms":0}]
    report=evaluate(cases,Generator(),"budget")
    assert report["metrics"]["grounded_exact_match"]==1
    assert report["metrics"]["negative_oracle_clean_abstention_rate"]==1
    assert report["metrics"]["actual_local_token_fit_rate"]==1

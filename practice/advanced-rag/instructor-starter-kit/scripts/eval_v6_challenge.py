"""Separate synthetic challenge fixture for retrieval diagnostics, not independent production truth."""
import argparse
import json
from pathlib import Path
from scripts.eval_v5_retrieval import evaluate

DOCS=[
 ("code",1,"가상 실습 장비 VPN-01 표시는 연결 점검 항목이다."),
 ("code",2,"가상 실습 장비 VPN-02 표시는 전원 점검 항목이다."),
 ("code",3,"가상 실습 장비 VPN-010 표시는 통신 점검 항목이다."),
 ("rules",1,"가상 교육 규정 제 10 조의 기록 담당은 교육 관리자이다."),
 ("rules",2,"가상 교육 규정 제 100 조의 기록 담당은 교육 참가자이다."),
 ("inspection",1,"가상 실습용 청색 점검표는 수요일에 확인한다."),
 ("inspection",2,"가상 실습용 적색 점검표는 금요일에 확인한다."),
 ("records",1,"가상 연습 문서의 변경 이력은 보관함 A에서 확인한다."),
 ("records",2,"가상 연습 문서의 폐기 이력은 보관함 B에서 확인한다."),
 ("noise",1,"가상 모의 실험 소리 센서는 주황색 표식으로 구분한다."),
 ("noise",2,"가상 모의 실험 조명 센서는 보라색 표식으로 구분한다."),
 ("distractor",1,"확인 절차 점검표 교육 기록 장비 센서 기록 점검 확인."),
]
CASES=[
 ("exact-01","VPN-01은 어떤 점검 항목인가요?",[("v6-code.pdf",1)]),
 ("exact-02","VPN-02 표시의 의미는?",[("v6-code.pdf",2)]),
 ("exact-010","vpn-010은 무엇을 점검하나요?",[("v6-code.pdf",3)]),
 ("article-10","제10조 기록 담당은?",[("v6-rules.pdf",1)]),
 ("article-100","제 100 조 담당은 누구인가요?",[("v6-rules.pdf",2)]),
 ("blue","청색 점검표 확인 요일은?",[("v6-inspection.pdf",1)]),
 ("red","적색 점검표는 언제 확인하나요?",[("v6-inspection.pdf",2)]),
 ("change","변경 이력 확인 위치는?",[("v6-records.pdf",1)]),
 ("disposal","폐기 이력은 어디서 확인하나요?",[("v6-records.pdf",2)]),
 ("sensor","소리 센서의 표식 색깔은?",[("v6-noise.pdf",1)]),
 ("light","조명 센서의 표식 색깔은?",[("v6-noise.pdf",2)]),
 ("multi","청색 점검표는 언제 확인하나요? 폐기 이력은 어디서 확인하나요?",
  [("v6-inspection.pdf",1),("v6-records.pdf",2)]),
 ("missing-code","VPN-03의 의미는?",[]),
 ("missing-date","교육 참가비는 얼마인가요?",[]),
 ("unrelated","오늘 서울 날씨는?",[]),
 ("missing-law","실제 산업안전보건법의 과태료는?",[]),
]
def corpus():
    return [{"id":f"v6-{name}:{page}:0","source":f"v6-{name}.pdf","page":page,
             "content":text,"material":"synthetic"} for name,page,text in DOCS]

def symptoms(case):
    m=case["metrics"]
    if m["hit"] is None:
        return ["NEGATIVE_RETRIEVAL_RETURN"] if m["returned_any"] else []
    result=[]
    if not m["hit"]:
        result.append("NO_GOLD_IN_TOP_K")
    elif m["recall"]<1:
        result.append("PARTIAL_GOLD_RECALL")
    if m["hit"] and m["mrr"]<1:
        result.append("FIRST_GOLD_BELOW_TOP1")
    return result

def run():
    report=evaluate(corpus(),CASES)
    report["scope"]="separate synthetic challenge fixtures; not a held-out production benchmark"
    for policy in report["policies"].values():
        for case in policy["cases"]:
            case["diagnostic_symptoms"]=symptoms(case)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    report=json.dumps(run(),ensure_ascii=False,indent=2)
    if args.report:
        if args.report.suffix.lower()!=".json":parser.error("use a new .json report")
        with args.report.open("x",encoding="utf-8") as stream:stream.write(report+"\n")
    print(report)
if __name__=="__main__":main()

"""Browser verification of built UI with intercepted API fixtures, no actual DB or model."""
import json, threading, hashlib, re, os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"ui-qa-artifacts"
OUT.mkdir(exist_ok=True)
A11Y=[]
def a11y(page,width,theme,name):
    if os.getenv("UI_AXE_AUDIT")!="1" or width not in (390,1920):return
    if not page.evaluate("typeof window.axe === 'object'"):
        page.add_script_tag(path=str(ROOT/"node_modules/axe-core/axe.min.js"))
    result=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})")
    A11Y.append({"width":width,"theme":theme,"screen":name,"violations":[{"id":v["id"],"impact":v["impact"],"nodes":len(v["nodes"]),"targets":[n["target"] for n in v["nodes"][:10]]} for v in result["violations"]],"passes":len(result["passes"]),"incomplete":len(result["incomplete"])})
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(ROOT/"dist")))
threading.Thread(target=server.serve_forever,daemon=True).start()
URL=f"http://127.0.0.1:{server.server_port}"
LONG="산업안전 근거 확인 및 검증 절차 "*60+"X"*600
SOURCES=[{"id":str(i),"source":"교육자료_"+"X"*150 if i==0 else f"교육자료 {i+1}","page":i+1} for i in range(24)]
def overflow(page):
    if not (page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")):raise AssertionError("page horizontal overflow")
    if not (page.locator(".task-page:not([hidden])").evaluate("(e)=>e.scrollWidth <= e.clientWidth + 1")):raise AssertionError("panel horizontal overflow")
def snap(page,name):
    # Full-page screenshots taken mid-scroll can place sticky headers in the middle of the image.
    # Verify real viewport geometry, then normalize the scroll position for the full-page evidence.
    y=page.evaluate("window.scrollY")
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=str(OUT/f"{name}.png"),full_page=True,animations="disabled")
    if re.search(r"-(?:query-long|query-mock|agent|documents|crud|answer-evaluation|structured-citation|agent-abstained|performance-comparison)$",name):
        width,theme,*_=name.split("-");a11y(page,int(width),theme,name)
    page.evaluate("(y)=>window.scrollTo(0,y)",y)
def exercise(page,width,theme):
    errors=[]
    page.on("pageerror",lambda err:errors.append(str(err)))
    state={"query":"long","agent":"DONE","pdf":"DONE","records":{},"next":1}
    def api(route):
        from urllib.parse import urlparse
        path=urlparse(route.request.url).path
        method=route.request.method
        def reply(body,status=200):return route.fulfill(status=status,json=body)
        if path=="/api/query/stream":
            events=[("progress",{"stage":"accepted"}),("progress",{"stage":"retrieved"}),("result",{"mode":"MOCK","route":"prevention","answer":"스트리밍 연결 확인","sources":[],"usage":{"embedding_calls":0,"llm_calls":0}})]
            return route.fulfill(status=200,content_type="text/event-stream",body="".join("event: "+k+"\ndata: "+json.dumps(v,ensure_ascii=False)+"\n\n" for k,v in events))
        if path=="/api/query":
            if state["query"]=="context":
                if not (route.request.post_data_json["previous_question"]=="안전모"):raise AssertionError("scripts/ui_browser_qa.py:51 check failed")
                return reply({"mode":"LIVE","route":"prevention","answer":"맥락 확인","sources":[],"usage":{"embedding_calls":1,"llm_calls":1}})
            if state["query"]=="error":return reply({"detail":"fixture refused"},403)
            if state["query"]=="network":return route.abort()
            if state["query"]=="pdf_source":
                data=b"%PDF-1.4 fixture"
                cid=hashlib.sha256(data).hexdigest()+":2:0"
                return reply({"mode":"LIVE","route":"prevention","answer_status":"ANSWER","answer":"확인 [출처: "+cid+"]",
                    "sources":[{"id":cid,"source":"fixture.pdf","page":2,"source_excerpt":"검토용 근거 텍스트"}],"cited_source_ids":[cid],"usage":{"embedding_calls":1,"llm_calls":1}})
            if state["query"]=="structured":
                return reply({"mode":"LIVE","route":"prevention","answer_status":"PARTIAL",
                    "answer":"**강조** *기울임* ~~삭제~~\n\n### 제목\n\n- 목록 [출처: fixture-cite-1]\n- 다른 항목\n\n| 항목 | 상태 |\n| --- | --- |\n| 확인 | 완료 |\n\n> 인용문\n\n`code`",
                    "sources":[{"id":"fixture-cite-1","source":"fixture.pdf","page":1,"source_excerpt":"검토용 근거 텍스트"},
                               {"id":"fixture-cite-2","source":"fixture.pdf","page":2}],
                    "cited_source_ids":["fixture-cite-1"],"usage":{"embedding_calls":1,"llm_calls":1,"input_tokens":500,"output_tokens":300,"reasoning_tokens":80,"elapsed_ms":2100}})
            if state["query"]=="incomplete":
                return reply({"mode":"LIVE","route":"prevention","answer":"미완성 문구","sources":[],
                              "usage":{"truncated":True,"embedding_calls":1,"llm_calls":1}})
            if state["query"]=="abstain":
                return reply({"mode":"LIVE","route":"regulation","answer":"검증된 근거가 없어 답변을 보류합니다.",
                              "answer_status":"ABSTAIN","sources":[{"id":"candidate","source":"fixture.pdf","page":2}],
                              "source_review":{"status":"REVIEW_ONLY","source_id":"candidate","source":"fixture.pdf","page":2,"excerpt":"검토 전용 원문입니다."},
                              "cited_source_ids":[],"usage":{"embedding_calls":1,"llm_calls":1}})
            return reply({"mode":"MOCK","route":"prevention","answer":LONG if state["query"]=="long" else "검증된 근거가 없어 답변을 보류합니다.","sources":SOURCES if state["query"]=="long" else [],"usage":{"embedding_calls":0,"llm_calls":0}})
        if path=="/api/quality/combination-evaluate":
            modes=("vector","full_hybrid","strict_rewrite","adaptive","adaptive_strict","linked_hop")
            sets={d:{m:{"recall":1.0,"negative_return_rate":0.0,"mean_selected":2,"mean_searches":1} for m in modes} for d in ("development","challenge","linked")}
            return reply({"mode":"OFFLINE","sets":sets,"live_promotion_allowed":False,"external_calls":0})
        if path=="/api/quality/retrieval-evaluate":
            metric={"recall":1,"mrr":.8,"ndcg":.9}
            cases=[{"case":"negative-fixture","metrics":{"hit":None,"returned_any":True}}]
            modes=("vector","candidate_hybrid","candidate_hybrid_filtered","full_hybrid","full_hybrid_filtered")
            return reply({"mode":"OFFLINE","case_count":8,"external_calls":0,
                "policies":{m:{"metrics":metric,"negative_return_rate":1,"cases":cases} for m in modes},
                "promotion_gate":{m:{"eligible_on_development_fixtures":True} for m in modes if m!="vector"}})
        if path=="/api/quality/answer-evaluate":
            s={"cases":6,"passed":4,"false_abstentions":1,"results":[{"case":"fixture","status_match":False,"rubric_pass":False}]}
            return reply({"mode":"OFFLINE","strategies":{"baseline":s,"hybrid":s}})
        if path=="/api/quality/evaluate":
            b={"case":"test","question":"합성 질문","expected":"ANSWER","actual":"ABSTAIN","passed":False,"context_chars":10,"elapsed_ms":2}
            h={**b,"actual":"ANSWER","passed":True}
            extra=[{**h,"case":f"pass-{i}","question":f"정상 합성 문항 {i}"} for i in range(6)]
            return reply({"baseline":{"correct":6,"total":7,"passed":False,"cases":[b,*extra]},"hybrid":{"correct":7,"total":7,"passed":True,"cases":[h,*extra]},"external_calls":0})
        if path=="/api/quality/documents":
            return reply({"mode":"OFFLINE","documents":[{"id":"fixture-doc","source":"합성 문서","chunks":2}]})
        if path=="/api/quality/documents/fixture-doc":
            return reply({"document":{"source":"합성 문서","pages":[1]},"chunks":[{"id":"c1","page":1,"content":"합성 문서 원문"}]})
        if path=="/api/quality/query":
            data=route.request.post_data_json
            if not (data["strategy"]=="hybrid" and data["document_ids"]==["fixture-doc"]):raise AssertionError("scripts/ui_browser_qa.py:99 check failed")
            return reply({"mode":"OFFLINE","decision":"PARTIAL","tasks":[{"query":"첫 질문","status":"SUPPORTED_EXCERPT","excerpt":"합성 문서의 원문","source_id":"fixture-1"},{"query":"두번째 질문","status":"NO_MATCH","excerpt":None,"source_id":None,"review_candidate":{"status":"REVIEW_ONLY","excerpt":"검토 후보 문장","source":"합성 문서","page":2,"source_id":"fixture-2"}}],"sources":[{"id":"fixture-1","source":"합성 문서","page":1,"text":"문맥 앞. 합성 문서의 원문. 문맥 뒤."}],"verification":{"passed":True,"semantic_verified":False},"stages":[{"stage":"plan","ms":1},{"stage":"retrieve","ms":2},{"stage":"extract","ms":1},{"stage":"verify","ms":1}],"usage":{"embedding_calls":0,"llm_calls":0,"search_calls":2,"context_chars":20,"elapsed_ms":5}})
        if path=="/api/documents/policy":return reply({"upload":"request-body","mode":"mock"})
        if path=="/api/documents":
            status=state["pdf"]
            return reply({"status":status,"mode":"MOCK","document_id":"test-"+"D"*150,"reason":"FILE_TOO_LARGE" if status=="LOCAL_REQUIRED" else None,"gate":{"page_count":2,"parser":"fixture-parser"},"chunks":4,"store_writes":0},201 if status=="DONE" else 413)
        if path=="/api/agent/runs/stream" and state["agent"]=="ABSTAINED":
            events=[("start",{"thread_id":"fixture-thread"}),("result",{"status":"ABSTAINED","decision":"ABSTAIN","reason":"NO_EVIDENCE","qtype":"simple","sources":[],"usage":{"llm_calls":0,"embedding_calls":1},"subagents":[{}]})]
            return route.fulfill(status=200,content_type="text/event-stream",body="".join("event: "+k+"\ndata: "+json.dumps(v,ensure_ascii=False)+"\n\n" for k,v in events))
        if path=="/api/agent/runs/stream":
            events=[("start",{"thread_id":"fixture-thread"}),("node",{"node":"retrieve","status":"DONE"}),("result",{"status":"DONE","decision":"ANSWER","answer":LONG+"\n[출처: 23]","sources":SOURCES,"usage":{"llm_calls":0,"embedding_calls":0},"materials":[],"verification":{"passed":True}})]
            return route.fulfill(status=200,content_type="text/event-stream",body="".join("event: "+k+"\ndata: "+json.dumps(v,ensure_ascii=False)+"\n\n" for k,v in events))
        if path=="/api/agent/runs/fixture-thread":return reply({"status":"DONE"})
        if path.startswith("/api/crud"):
            if route.request.headers.get("authorization")!="Bearer fixture-only":return reply({"detail":"Unauthorized CRUD request"},403)
            rows=state["records"]
            if path=="/api/crud":
                if method=="GET":return reply({"items":list(rows.values()),"next_before_id":None})
                item=state["next"];state["next"]+=1
                row={"id":item,"content":route.request.post_data_json["content"],"created_at":"2026-01-01T00:00:00Z"}
                rows[item]=row
                return reply(row,201)
            item=int(path.rsplit("/",1)[1])
            if method=="GET":return reply(rows[item])
            if method=="PATCH":
                rows[item]["content"]=route.request.post_data_json["content"]
                return reply(rows[item])
            if method=="DELETE":
                rows.pop(item)
                return reply({"id":item})
        return reply({"detail":"unexpected fixture"},500)
    page.route("**/api/**",api)
    page.goto(URL)
    expect(page.get_by_role("heading",name="RAG 질의",exact=True)).to_be_visible()
    if theme=="dark":page.get_by_role("button",name="다크 모드로 변경").click()
    expect(page.locator("html")).to_have_attribute("data-theme",theme)
    page.evaluate("""async()=>{await document.fonts.load('400 14px "Pretendard Variable"','산업안전 AI');await document.fonts.ready}""")
    if not (page.evaluate("""()=>Array.from(document.fonts).some(f=>f.family.includes('Pretendard Variable')&&f.status==='loaded')""")):raise AssertionError("scripts/ui_browser_qa.py:136 check failed")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme",theme)
    page.keyboard.press("Tab")
    expect(page.get_by_role("link",name="본문으로 이동")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#main-content")).to_be_focused()
    overflow(page)
    if not (page.locator(".footer").evaluate("(e)=>getComputedStyle(e).borderTopWidth")=="0px"):raise AssertionError("scripts/ui_browser_qa.py:144 check failed")
    if not (page.locator("#query .pane-heading").first.evaluate("(e)=>getComputedStyle(e).gap")=="4px"):raise AssertionError("scripts/ui_browser_qa.py:145 check failed")
    if not (page.locator("#query .field-label").first.evaluate("(e)=>getComputedStyle(e).marginBottom")=="8px"):raise AssertionError("scripts/ui_browser_qa.py:146 check failed")
    expect(page.locator("#query .result-pane")).to_have_attribute("data-empty","true")
    common_width=page.locator(".content").bounding_box()["width"]
    def geometry(panel):
        styles=page.locator(f"#{panel} .panel-body").evaluate("""e=>{const root=getComputedStyle(document.documentElement),px=(x,k)=>parseFloat(getComputedStyle(x)[k]),token=k=>parseFloat(root.getPropertyValue(k));const shown=x=>x.getClientRects().length>0;return {section:token("--type-section"),heading:px(e.querySelector(".pane-heading h2,.pane-heading h3"),"fontSize"),control:token("--control-height"),buttons:Array.from(e.querySelectorAll("button.primary,button.select-trigger")).filter(shown).map(x=>px(x,"minHeight")),body:token("--type-body"),labels:Array.from(e.querySelectorAll(".field-label")).filter(shown).map(x=>px(x,"fontSize"))}}""")
        if not (styles["heading"]==styles["section"] and all(x>=styles["control"] for x in styles["buttons"]) and all(x==styles["body"] for x in styles["labels"])):raise AssertionError((panel,styles))
        if not (abs(page.locator(".content").bounding_box()["width"]-common_width)<1):raise AssertionError("scripts/ui_browser_qa.py:152 check failed")
        spacing=page.locator(f"#{panel} .panel-body").evaluate("""e=>{const f=e.querySelector(".task-form"),r=e.querySelector(".result-pane"),root=getComputedStyle(document.documentElement),content=document.querySelector(".content"),header=document.querySelector(".header-inner"),intro=document.querySelector(".intro"),rect=x=>x.getBoundingClientRect(),px=(x,k)=>parseFloat(getComputedStyle(x)[k]),token=k=>parseFloat(root.getPropertyValue(k));return {pane:token("--pane-inset"),left: px(f,"paddingLeft"),right:px(r,"paddingLeft"),topLeft:px(f,"paddingTop"),topRight:px(r,"paddingTop"),outer:px(content,"paddingLeft"),header:px(header,"paddingLeft"),edgeDelta:Math.abs(rect(e).left-rect(intro).left),headingLeft:rect(f.querySelector(".pane-heading")).left-rect(f).left,headingRight:rect(r.querySelector(".pane-heading")).left-rect(r).left,headingGap:px(f.querySelector(".pane-heading"),"marginBottom"),fieldGap:token("--field-gap")}}""")
        if not (all(abs(spacing[k]-spacing["pane"])<1 for k in ("left","right","topLeft","topRight"))):raise AssertionError((panel,spacing))
        if not (spacing["outer"]==spacing["header"] and spacing["edgeDelta"]<1):raise AssertionError((panel,spacing))
        if not (abs(spacing["headingLeft"]-spacing["pane"])<1 and abs(spacing["headingRight"]-spacing["pane"])<=1.1):raise AssertionError((panel,spacing))
        if not (spacing["headingGap"]==spacing["fieldGap"]):raise AssertionError((panel,spacing))
        left,right=page.locator(f"#{panel} .panel-body").evaluate("""e=>{const rect=x=>{const r=x.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}};return [rect(e.querySelector('.task-form')),rect(e.querySelector('.result-pane'))]}""")
        if width>900:
            if not (abs(left["y"]-right["y"])<2):raise AssertionError((panel,left,right))
            if not (abs(right["x"]-(left["x"]+left["width"]))<2):raise AssertionError((panel,left,right))
            if not (abs(left["width"]/(left["width"]+right["width"])-0.4)<0.01):raise AssertionError("scripts/ui_browser_qa.py:162 check failed")
        else:
            if not (right["y"]>=left["y"]+left["height"]-1):raise AssertionError((panel,left,right))
    geometry("query")
    label=page.locator("label[for=rag-question]").bounding_box();field=page.locator("#rag-question").bounding_box()
    if not (abs(field["y"]-label["y"]-label["height"]-8)<1):raise AssertionError((label,field))
    def idle_geometry(panel):
        surface=page.locator(f"#{panel} .panel-body")
        if not (surface.evaluate("e=>getComputedStyle(e).borderTopWidth") == "1px"):raise AssertionError("scripts/ui_browser_qa.py:170 check failed")
        empty=page.locator(f"#{panel} .empty-result").first
        if not (empty.evaluate("e=>getComputedStyle(e).minHeight") == "0px"):raise AssertionError("scripts/ui_browser_qa.py:172 check failed")
        if not (page.locator(f"#{panel} .result-pane").evaluate("e=>getComputedStyle(e).minHeight") == "0px"):raise AssertionError("scripts/ui_browser_qa.py:173 check failed")
        if not (empty.evaluate("e=>getComputedStyle(e).justifyContent") == "flex-start"):raise AssertionError("scripts/ui_browser_qa.py:174 check failed")
    idle_geometry("query")
    if not (page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()") == ("#8ab8ff" if theme=="dark" else "#2468d8")):raise AssertionError("scripts/ui_browser_qa.py:176 check failed")
    page.locator("#query .suggestions button").first.click()
    expect(page.locator("#rag-question")).to_have_value("작업 현장에서 안전모 착용 기준은 무엇인가요?")
    expect(page.locator("#rag-question")).to_be_focused()
    page.locator("#rag-question").fill("")
    snap(page,f"{width}-{theme}-query-empty")
    run=page.get_by_role("button",name="질문하기",exact=True)
    expect(run).to_be_disabled()
    checkbox=page.get_by_role("checkbox",name="실제 모델 사용 (LIVE)",exact=True)
    checkbox.focus()
    page.keyboard.press("Space")
    expect(page.locator("#rag-token")).to_be_visible()
    page.keyboard.press("Space")
    expect(page.locator("#rag-token")).to_have_count(0)
    page.locator("#rag-question").fill("안전모")
    run.click()
    expect(page.locator("#status")).to_have_attribute("data-http-status","200")
    expect(page.locator("#query .source-list li")).to_have_count(24)
    more=page.locator("#query .more-sources")
    expect(more).not_to_have_attribute("open","")
    expect(page.locator("#rag-source-24")).not_to_be_visible()
    more.locator("summary").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#rag-source-24")).to_be_visible()
    page.keyboard.press("Enter")
    expect(page.locator("#rag-source-24")).not_to_be_visible()
    summary=page.locator("#query .technical-summary summary")
    summary.focus()
    page.keyboard.press("Enter")
    expect(page.locator("#query .technical-summary")).to_have_attribute("open","")
    raw=page.locator("#body")
    expect(raw).to_have_attribute("tabindex","0")
    raw.focus()
    expect(raw).to_be_focused()
    summary.focus()
    overflow(page)
    snap(page,f"{width}-{theme}-query-long")
    page.keyboard.press("Enter")
    expect(page.locator("#query .technical-summary")).not_to_have_attribute("open","")
    for scenario in ("mock","error","network"):
        state["query"]=scenario;run.click()
        expect(page.locator("#status")).to_have_attribute("data-http-status",{"mock":"200","error":"403","network":""}[scenario])
        expect(page.locator("#status")).to_have_attribute("data-tone","success" if scenario=="mock" else "error")
        if scenario=="mock":
            expect(page.locator("#rag-answer")).to_have_count(0)
            expect(page.locator("#mock-result-title")).to_have_text("연결이 정상이에요")
            expect(page.locator(".mock-metrics dd")).to_have_text(["0회","0회","0개"])
            expect(page.locator("#query .technical-summary")).to_be_visible()
            snap(page,f"{width}-{theme}-query-mock")
        overflow(page)
    page.get_by_role("button",name="진행 단계 표시 꺼짐").click()
    run.click()
    expect(page.locator("#mock-result-title")).to_have_text("연결이 정상이에요")
    page.get_by_role("button",name="진행 단계 표시 켜짐").click()
    # Exercise real Markdown parsing and citation navigation with intercepted LIVE fixtures only.
    checkbox.check()
    page.locator("#rag-token").fill("fixture-only")
    state["query"]="structured"
    run.click()
    expect(page.locator("#status")).to_contain_text("일부 답변 확보")
    expect(page.locator("#rag-answer strong")).to_have_text("강조")
    expect(page.locator("#rag-answer em")).to_have_text("기울임")
    expect(page.locator("#rag-answer del")).to_have_text("삭제")
    expect(page.locator("#rag-answer table")).to_be_visible()
    expect(page.locator("#rag-answer ul li")).to_have_count(2)
    expect(page.locator("#rag-answer blockquote")).to_be_visible()
    expect(page.locator("#rag-answer code")).to_have_text("code")
    expect(page.locator("#query .source-list li").first).to_contain_text("답변에 인용됨")
    expect(page.locator("#query .source-list li").last).to_contain_text("검색 후보")
    page.locator("#rag-answer .answer-citation").click()
    expect(page.locator("#rag-source-1")).to_be_focused()
    expect(page.locator("#rag-source-1 details")).to_have_attribute("open","")
    expect(page.locator("#rag-source-1 .source-preview-body")).to_have_text("검토용 근거 텍스트")
    overflow(page)
    perf=page.get_by_role("region",name="실제 실행 성능")
    expect(perf).to_contain_text("800 이하")
    expect(perf).to_contain_text("2.10초")
    snap(page,f"{width}-{theme}-structured-citation")
    context=page.get_by_role("checkbox",name="이전 질문의 대상과 조건 이어받기")
    expect(context).to_be_visible()
    context.check()
    page.locator("#rag-question").fill("그 조건은?")
    state["query"]="context";run.click()
    expect(page.locator("#rag-answer")).to_have_text("맥락 확인")
    page.get_by_role("button",name="이전 질문 지우기").click()
    expect(context).to_have_count(0)
    page.locator("#rag-question").fill("안전모")
    state["query"]="pdf_source";run.click()
    source_pdf=page.locator(".source-pdf-access")
    expect(source_pdf).to_be_visible()
    source_pdf.get_by_label("원본 PDF 선택").set_input_files({"name":"fixture.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.4 wrong"})
    expect(source_pdf.get_by_role("alert")).to_contain_text("일치하지")
    source_pdf.get_by_label("원본 PDF 선택").set_input_files({"name":"fixture.pdf","mimeType":"application/pdf","buffer":b"%PDF-1.4 fixture"})
    expect(source_pdf.get_by_role("link",name="2페이지 열기")).to_have_attribute("href",re.compile(r"^blob:.*#page=2$"))
    review={"schema":"pdf-review-v1","original_sha256":hashlib.sha256(b"%PDF-1.4 fixture").hexdigest(),
            "pages":[{"page":2,"width":1,"height":1,"png_base64":"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=",
                      "marks":[{"excerpt":"검토용 근거 텍스트","rect":[0,0,1,1]}]}]}
    review_input=source_pdf.get_by_label("로컬 검토 JSON 선택")
    wrong={**review,"original_sha256":"0"*64}
    review_input.set_input_files({"name":"review.json","mimeType":"application/json","buffer":json.dumps(wrong).encode()})
    expect(source_pdf.get_by_role("alert")).to_contain_text("일치하는 검토 좌표")
    review_input.set_input_files({"name":"review.json","mimeType":"application/json","buffer":json.dumps(review).encode()})
    expect(source_pdf.get_by_role("img",name="2페이지 근거 강조")).to_be_visible()
    expect(source_pdf.locator("svg rect")).to_have_count(1)
    overflow(page)
    state["query"]="incomplete";run.click()
    expect(page.locator("#status")).to_contain_text("답변 생성 미완료")
    expect(page.locator("#rag-answer")).to_have_count(0)
    state["query"]="abstain";run.click()
    expect(page.locator("#status")).to_contain_text("답변 보류")
    expect(page.locator("#status")).to_have_attribute("data-tone","warning")
    expect(page.locator("#query .source-list li")).to_have_count(1)
    review=page.locator("#query .review-candidate")
    expect(review).to_have_count(1)
    expect(review.locator("blockquote")).not_to_be_visible()
    review.locator("summary").focus()
    page.keyboard.press("Enter")
    expect(review.locator("blockquote")).to_have_text("검토 전용 원문입니다.")
    expect(page.locator("#rag-answer")).not_to_contain_text("검토 전용 원문입니다.")
    expect(page.locator("#status")).to_contain_text("답변 보류")
    overflow(page)
    page.keyboard.press("Enter")
    expect(review.locator("blockquote")).not_to_be_visible()
    checkbox.uncheck()
    state["query"]="mock"
    mode=page.locator("#rag-quality-mode")
    mode.focus()
    page.keyboard.press("Space")
    expect(mode).to_have_attribute("aria-expanded","true")
    expect(page.get_by_role("listbox")).to_be_visible()
    expect(page.get_by_role("option",name="MOCK · 연결 확인")).to_have_attribute("aria-selected","true")
    if not (page.get_by_role("listbox").evaluate("(e)=>getComputedStyle(e).backgroundColor")==("rgb(32, 36, 43)" if theme=="dark" else "rgb(255, 255, 255)")):raise AssertionError("scripts/ui_browser_qa.py:296 check failed")
    overflow(page)
    snap(page,f"{width}-{theme}-dropdown-mode-open")
    page.keyboard.press("ArrowDown")
    expect(page.get_by_role("option",name="OFFLINE · 합성 문서 검색")).to_have_attribute("data-active","true")
    page.keyboard.press("Enter")
    expect(mode).to_have_attribute("aria-expanded","false")
    expect(mode).to_contain_text("OFFLINE")
    expect(page.locator("#quality-document")).to_be_enabled()
    strategy=page.locator("#quality-strategy")
    strategy.click()
    expect(page.get_by_role("option",name="Hybrid · 벡터 + 키워드")).to_have_attribute("aria-selected","true")
    snap(page,f"{width}-{theme}-dropdown-strategy-open")
    page.keyboard.press("Escape")
    expect(strategy).to_have_attribute("aria-expanded","false")
    expect(strategy).to_be_focused()
    doc=page.locator("#quality-document")
    doc.click()
    expect(page.get_by_role("option",name="전체 합성 문서")).to_have_attribute("aria-selected","true")
    snap(page,f"{width}-{theme}-dropdown-document-open")
    page.get_by_role("option",name="합성 문서 (2개)").click()
    expect(doc).to_contain_text("합성 문서 (2개)")
    expect(doc).to_have_attribute("aria-expanded","false")
    page.locator("#rag-question").fill("복합 질문")
    run.click()
    expect(page.locator("#status")).to_contain_text("일부 근거 확보")
    expect(page.locator(".quality-task-list li")).to_have_count(2)
    expect(page.locator(".quality-task-list")).to_contain_text("근거 미확보")
    expect(page.locator(".quality-progress")).to_contain_text("의미 검증: 미실행")
    overflow(page)
    page.locator(".source-preview summary").click()
    expect(page.locator(".source-preview mark")).to_have_text("합성 문서의 원문")
    review=page.locator(".review-candidate")
    expect(review).to_have_count(1)
    review.locator("summary").click()
    expect(review).to_contain_text("검토 후보 문장")
    expect(review).to_contain_text("답변 아님")
    overflow(page)
    overflow(page)
    snap(page,f"{width}-{theme}-quality-partial")
    mode.click()
    page.get_by_role("option",name="MOCK · 연결 확인").click()
    expect(mode).to_contain_text("MOCK")
    expect(page.locator("#quality-strategy")).to_have_count(0)
    def nav(name):
        link=page.get_by_role("navigation",name="주요 기능").get_by_role("link",name=name,exact=True)
        link.focus()
        page.keyboard.press("Enter")
        guide=page.locator(".workflow-guide")
        guide.locator("summary").click()
        expect(guide.locator("li")).to_have_count(3)
        overflow(page)
        guide.locator("summary").click()
    nav("Agent 실행")
    geometry("agent")
    idle_geometry("agent")
    snap(page,f"{width}-{theme}-agent-empty")
    page.locator("#agent-question").fill("복합 질문")
    page.locator("#agent-run").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#agent-status")).to_have_attribute("data-status","DONE")
    expect(page.locator("#agent .source-list li")).to_have_count(24)
    expect(page.locator("#agent-source-24")).not_to_be_visible()
    page.locator("#agent-answer a.answer-citation").last.click()
    expect(page.locator("#agent .more-sources")).to_have_attribute("open","")
    expect(page.locator("#agent-source-24")).to_be_focused()
    page.locator("#agent").get_by_role("button",name="상태",exact=True).click()
    expect(page.locator(".action-result")).to_contain_text("요청 성공")
    overflow(page)
    snap(page,f"{width}-{theme}-agent")
    state["agent"]="ABSTAINED"
    page.locator("#agent-run").click()
    expect(page.locator("#agent-status")).to_have_attribute("data-tone","warning")
    expect(page.locator("#agent-status")).to_contain_text("답변 보류")
    page.locator("#agent").get_by_role("button",name="상태",exact=True).click()
    expect(page.locator(".action-result .metrics")).to_have_attribute("data-count","1")
    if not (page.locator(".action-result .metrics>div").evaluate("(e)=>Math.abs(e.getBoundingClientRect().width-e.parentElement.clientWidth)<2")):raise AssertionError("scripts/ui_browser_qa.py:372 check failed")
    overflow(page)
    snap(page,f"{width}-{theme}-agent-abstained")
    nav("문서 등록")
    geometry("documents")
    idle_geometry("documents")
    snap(page,f"{width}-{theme}-documents-empty")
    expect(page.locator("#documents button.primary")).to_be_disabled()
    page.get_by_role("button",name="문서 목록 보기").click()
    expect(page.locator(".library-meta")).to_contain_text("합성 문서")
    page.locator(".library-chunks summary").click()
    expect(page.locator(".library-chunks .source-preview-body")).to_be_visible()
    overflow(page)
    snap(page,f"{width}-{theme}-synthetic-library")
    page.get_by_role("button",name="목록 닫기").click()
    page.locator("#document-file").set_input_files({"name":"산업안전_"+"X"*180+".pdf","mimeType":"application/pdf","buffer":b"%PDF-fixture"})
    page.locator("#document-token").fill("fixture-only")
    overflow(page)
    page.locator("#documents button.primary").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#doc-status")).to_have_attribute("data-doc-status","DONE")
    overflow(page)
    snap(page,f"{width}-{theme}-pdf")
    state["pdf"]="LOCAL_REQUIRED"
    page.locator("#documents button.primary").click()
    expect(page.locator("#doc-status")).to_have_attribute("data-doc-status","LOCAL_REQUIRED")
    expect(page.locator("#doc-status")).to_have_attribute("data-tone","warning")
    overflow(page)
    nav("데이터 관리")
    geometry("database")
    idle_geometry("database")
    snap(page,f"{width}-{theme}-database-empty")
    page.locator("#crud-token").fill("fixture-only")
    page.locator("#crud-content").fill("X"*1000)
    page.locator("#database button.primary").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".crud-row")).to_have_count(1)
    if not (page.locator(".crud-row").evaluate("(e)=>getComputedStyle(e).borderBottomWidth")=="0px"):raise AssertionError("scripts/ui_browser_qa.py:409 check failed")
    overflow(page)
    snap(page,f"{width}-{theme}-crud")
    page.locator("#crud-filter").fill("no-match")
    expect(page.locator(".crud-row")).to_have_count(0)
    page.locator("#crud-filter").fill("")
    expect(page.locator(".crud-row")).to_have_count(1)
    page.locator(".crud-row").get_by_role("button",name="수정",exact=True).click()
    expect(page.locator("#crud-content")).to_be_focused()
    page.locator("#crud-content").fill("updated")
    page.locator("#database button.primary").click()
    expect(page.locator(".crud-row")).to_contain_text("updated")
    page.locator(".crud-row").get_by_role("button",name="삭제",exact=True).click()
    expect(page.locator(".delete-confirm").get_by_role("button",name="취소",exact=True)).to_be_focused()
    expect(page.locator("dialog.delete-confirm")).to_have_attribute("open","")
    page.keyboard.press("Tab")
    expect(page.get_by_role("button",name="삭제 확인",exact=True)).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator(".delete-confirm")).to_have_count(0)
    expect(page.locator(".crud-row").get_by_role("button",name="삭제",exact=True)).to_be_focused()
    page.locator(".crud-row").get_by_role("button",name="삭제",exact=True).click()
    page.get_by_role("button",name="삭제 확인",exact=True).click()
    expect(page.locator(".crud-row")).to_have_count(0)
    expect(page.locator(".delete-confirm")).to_have_count(0)
    expect(page.locator(".crud-list-head button")).to_be_focused()
    nav("품질 평가")
    geometry("quality")
    jump=page.get_by_role("navigation",name="평가 영역 바로가기")
    jump.get_by_role("button",name="답변 품질").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#quality-answer-title")).to_be_focused()
    overflow(page)
    page.get_by_role("button",name="평가 실행하기").click()
    expect(page.locator(".quality-comparison")).to_be_visible()
    expect(page.locator(".quality-case-list li")).to_have_count(5)
    pagination=page.get_by_role("group",name="문항 페이지")
    pagination.get_by_role("button",name="다음").click()
    expect(page.locator(".quality-case-list li")).to_have_count(2)
    expect(pagination.get_by_role("status")).to_contain_text("2 / 2")
    pagination.get_by_role("button",name="이전").click()
    expect(page.locator(".quality-case-list li")).to_have_count(5)
    page.get_by_role("button",name="불일치",exact=True).click()
    expect(page.locator(".quality-case-list li")).to_have_count(1)
    overflow(page)
    snap(page,f"{width}-{theme}-quality-evaluation")
    page.get_by_role("button",name="검색 순위 평가하기").click()
    expect(page.locator(".retrieval-policy-card")).to_have_count(5)
    expect(page.get_by_role("region",name="검색 순위 평가",exact=True)).to_contain_text("개발 질문 8개")
    expect(page.locator(".retrieval-diagnosis")).to_contain_text("범위 밖 질문에도 검색 결과 반환")
    overflow(page)
    snap(page,f"{width}-{theme}-retrieval-evaluation")
    page.get_by_role("button",name="검색 기능 조합 비교하기").click()
    combo=page.get_by_role("region",name="검색 기능 조합 비교")
    expect(combo.locator(".retrieval-policy-card")).to_have_count(6)
    combo.get_by_role("button",name="참조 연결 문항").click()
    expect(combo.get_by_role("button",name="참조 연결 문항")).to_have_attribute("aria-pressed","true")
    expect(combo).to_contain_text("참조 연결 검색")
    overflow(page)
    snap(page,f"{width}-{theme}-combination-evaluation")
    page.get_by_role("button",name="답변 판정 평가하기").click()
    answer=page.get_by_role("region",name="답변 판정 평가")
    expect(answer).to_contain_text("잘못된 보류 1건")
    expect(answer).to_contain_text("재검토 필요")
    overflow(page)
    perf=page.get_by_role("region",name="LIVE 성능 비교")
    expect(perf).to_contain_text("2,921")
    expect(perf).to_contain_text("미측정")
    expect(perf).to_contain_text("보고서 선택")
    page.keyboard.press("Tab")
    perf.get_by_label("로컬 LIVE 비교 보고서").focus()
    expect(perf.get_by_label("로컬 LIVE 비교 보고서")).to_be_focused()
    if not (perf.locator(".performance-picker-trigger").evaluate("(e)=>getComputedStyle(e).outlineWidth")=="2px"):raise AssertionError("scripts/ui_browser_qa.py:480 check failed")
    perf.get_by_label("로컬 LIVE 비교 보고서").set_input_files({"name":"bad.json","mimeType":"application/json","buffer":b"{}"})
    expect(perf.get_by_role("alert")).to_be_visible()
    group={"requests":1,"baseline":{"correct":1,"chat_tokens":{"median":1000},"server_ms":{"median":3000}},"candidate":{"correct":1,"chat_tokens":{"median":700},"server_ms":{"median":2000}}}
    report={"promotion_allowed":False,"historical_comparison_status":"NOT_COMPARABLE","comparison_status":"COMPARABLE","positive":group,"abstain":group,"total_token_target":{"limit_chat_tokens":800,"requests":2,"quality_and_budget_pass":2,"status":"PASS"}}
    perf.get_by_label("로컬 LIVE 비교 보고서").set_input_files({"name":"report.json","mimeType":"application/json","buffer":json.dumps(report).encode()})
    expect(perf.get_by_role("status")).to_contain_text("2/2건")
    expect(perf).to_contain_text("report.json")
    overflow(page)
    snap(page,f"{width}-{theme}-performance-comparison")
    perf.get_by_role("button",name="보고서 지우기").click()
    expect(perf).to_contain_text("미측정")
    snap(page,f"{width}-{theme}-answer-evaluation")
    icons=page.evaluate("""()=>Array.from(document.querySelectorAll("svg.ui-icon")).filter(e=>e.getClientRects().length).map(e=>{let s=getComputedStyle(e);return [parseFloat(s.width),parseFloat(s.height),parseFloat(s.strokeWidth)]})""")
    if not (all(w==h and w in (16,18,22) and stroke in (1.65,2) for w,h,stroke in icons)):raise AssertionError(icons)
    if not (not errors):raise AssertionError(errors)
    print(f"PASS {width}px {theme}: fonts, navigation, keyboard, long content, result states, CRUD")
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (320,390,768,1024,1440,1920):
            for theme in ("light","dark"):
                context=browser.new_context(viewport={"width":width,"height":900},reduced_motion="reduce")
                exercise(context.new_page(),width,theme)
                context.close()
        browser.close()
    if os.getenv("UI_AXE_AUDIT")=="1":
        if not (A11Y):raise AssertionError("axe did not audit any states")
        violations=[(s["screen"],v["id"]) for s in A11Y for v in s["violations"]]
        if not (not violations):raise AssertionError(f"Accessibility regression: {violations}")
finally:
    if A11Y:
        (OUT/"a11y-report.json").write_text(json.dumps({"scope":"automated WCAG rules; not manual accessibility certification","screens":A11Y},ensure_ascii=False,indent=2),encoding="utf-8")
        print("AXE_AUDIT",json.dumps({"screens":len(A11Y),"violations":sum(len(x["violations"]) for x in A11Y),"rules":sorted({v["id"] for x in A11Y for v in x["violations"]})}))
    server.shutdown()

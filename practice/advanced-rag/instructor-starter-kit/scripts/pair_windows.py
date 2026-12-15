
"""긴 근거를 제한된 겹침 창으로 평가한다. 가설은 절단하지 않는다."""
from time import perf_counter

class MeasuredScores(list):
    def __init__(self,values,metrics):
        super().__init__(values)
        self.metrics=metrics

def premise_windows(premise,claim,fits,*,max_windows=8):
    if not premise or not claim or not fits("",claim):
        raise ValueError("claim exceeds token budget")
    pending=[premise];result=[]
    while pending:
        text=pending.pop(0)
        if fits(text,claim):
            result.append(text)
        else:
            if len(text)<8:raise ValueError("premise exceeds token budget")
            mid=len(text)//2
            # Keep both halves and overlap, so a condition near a boundary is not lost.
            overlap=min(64,len(text)//8)
            pending[0:0]=[text[:mid+overlap],text[mid-overlap:]]
        if len(result)+len(pending)>max_windows:
            raise ValueError("window budget exceeded")
    return result

def reduce_windows(scores):
    if not scores:raise ValueError("missing windows")
    # Any strong contradiction wins; otherwise choose strongest support.
    # Return an actual model distribution, not fabricated averaged probabilities.
    contrary=max(scores,key=lambda x:x["contradiction"])
    return contrary if contrary["contradiction"]>.20 else max(scores,key=lambda x:x["entailment"])

def measurements(wait,started,pairs,windows,max_tokens):
    return {"wait_ms":round((started-wait)*1000,2),"execution_ms":round((perf_counter()-started)*1000,2),
            "pairs":pairs,"windows":windows,"token_limit":max_tokens}

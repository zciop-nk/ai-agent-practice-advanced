
from scripts.eval_v8_public import sample,nli_metrics
def test_balanced_sampling_and_nli_heldout_separation():
    rows=[{"guid":f"{i}-{j}","label":i,"premise":str(i),"hypothesis":"q"} for i in range(3) for j in range(4)]
    picked=sample(rows,"label",4,[0,1,2])
    labels=("entailment","neutral","contradiction")
    def score(pairs):
        return [{k:(.98 if k==labels[int(p)] else .01) for k in labels} for p,_ in pairs]
    report=nli_metrics(picked,score)
    assert report["accuracy"]==1 and report["heldout_cases"]==6
    assert not report["promotion_allowed"]
    assert report["heldout_candidate"]["false_support_rate"]==0

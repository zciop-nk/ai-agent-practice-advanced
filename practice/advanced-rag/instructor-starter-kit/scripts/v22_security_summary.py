"""Summarize scanner evidence without copying source lines or claiming a clean audit."""
import json,sys
from pathlib import Path
from collections import Counter

def main():
    root=Path("security-evidence")
    exit_codes=list(map(int,sys.argv[1:]))
    names=("bandit","pip-audit","npm-audit")
    if len(exit_codes)!=3:raise ValueError("expected 3 exit codes")
    report={"scope":"static scan and dependency advisory lookup, not independent audit","scanners":{},"promotion_allowed":False}
    for name,code in zip(names,exit_codes):
        try:
            data=json.loads((root/(name+".json")).read_text(encoding="utf-8"))
            if name=="bandit":
                if not isinstance(data.get("results"),list) or data.get("errors"):raise ValueError("scan errors")
                issues=data["results"]
                if any(x.get("issue_severity") not in ("LOW","MEDIUM","HIGH") for x in issues):
                    raise ValueError("invalid severity")
                details={"severities":dict(Counter(x["issue_severity"] for x in issues)),
                         "high":[{"file":x["filename"],"line":x["line_number"],"rule":x["test_id"]} for x in issues if x["issue_severity"]=="HIGH"],
                         "rule_counts":dict(Counter(x.get("test_id","UNKNOWN") for x in issues)),
                         "low_review_inventory":[{"file":x.get("filename"),"line":x.get("line_number"),
                           "rule":x.get("test_id","UNKNOWN"),"confidence":x.get("issue_confidence")}
                           for x in issues if x["issue_severity"]=="LOW"]}
                n=len(issues)
            elif name=="pip-audit":
                if not isinstance(data.get("dependencies"),list):raise ValueError("audit response invalid")
                deps=data["dependencies"]
                if any(not isinstance(x,dict) or not x.get("name") or
                       (not x.get("skip_reason") and not isinstance(x.get("vulns"),list)) for x in deps):
                    raise ValueError("invalid dependency record")
                details={"skipped":sum(bool(x.get("skip_reason")) for x in deps),"advisories":[{"package":x["name"],"id":v["id"]} for x in deps for v in x.get("vulns",[])]}
                n=len(details["advisories"])
            else:
                if "error" in data or not isinstance(data.get("metadata",{}).get("vulnerabilities"),dict):raise ValueError("audit response invalid")
                details={"severities":data["metadata"]["vulnerabilities"]}
                n=details["severities"]["total"]
                counts=[details["severities"][k] for k in ("info","low","moderate","high","critical")]
                if any(type(v) is not int or v<0 for v in counts) or sum(counts)!=n:
                    raise ValueError("invalid advisory counts")
            if type(n) is not int or n<0 or code!=(1 if n else 0):
                raise ValueError("scanner exit inconsistent")
            report["scanners"][name]={"status":"FINDINGS" if n else "NO_FINDINGS_REPORTED","count":n,"exit":code,**details}
        except Exception as e:
            report["scanners"][name]={"status":"ERROR","exit":code,"error_type":type(e).__name__}
    report["review_required"]=any(x["status"]!="NO_FINDINGS_REPORTED" or x.get("skipped",0)>0 for x in report["scanners"].values())
    # A successful scan is not a release approval. Unfixed advisories and scan errors block release.
    report["release_status"]="HOLD" if report["review_required"] else "SCANNED_NO_FINDINGS"
    (root/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    return int(any(x["status"]=="ERROR" for x in report["scanners"].values()))
if __name__=="__main__":raise SystemExit(main())

"""Fresh CI installation gate: reject the vulnerable upstream distribution and imports."""
import importlib.util
from importlib.metadata import version,PackageNotFoundError

def verify():
    try:version("orjson")
    except PackageNotFoundError:pass
    else:raise RuntimeError("vulnerable orjson distribution still installed")
    if importlib.util.find_spec("orjson") is not None:
        raise RuntimeError("unexpected orjson module present")
    import meteorjson
    test={"한글":[1,"근거",True,None]}
    if meteorjson.loads(meteorjson.dumps(test))!=test:
        raise RuntimeError("replacement serializer contract failed")
    return {"orjson_installed":False,"meteorjson":version("meteorjson"),"langsmith":version("langsmith"),"langgraph-sdk":version("langgraph-sdk")}
if __name__=="__main__":
    import json
    print("JSON_DEPENDENCY_GATE",json.dumps(verify()))

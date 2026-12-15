"""Disposable CI scale comparison, 1k/10k 256-dimensional synthetic vectors.
Not an operational migration or actual embedding benchmark."""
import argparse,json,os,random
from pathlib import Path
from statistics import mean,median
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import psycopg

ARGS=dict(host="127.0.0.1",port=5432,dbname="parent_ci",user="postgres",password="ci-only-password",connect_timeout=5)
SQL="SELECT id FROM ax2_scale_ci.vectors ORDER BY embedding OPERATOR(extensions.<=>) %s::extensions.vector LIMIT 10"
def vector(v):return "["+",".join(f"{x:.7f}" for x in v)+"]"
def query(conn,v,exact,ef=80):
    with conn.cursor() as c:
        c.execute("SET LOCAL statement_timeout='20s'")
        c.execute("SET LOCAL enable_indexscan="+("off" if exact else "on"))
        c.execute("SET LOCAL enable_bitmapscan="+("off" if exact else "on"))
        c.execute("SET LOCAL enable_seqscan="+("on" if exact else "off"))
        if ef not in (20,40,80,160):raise ValueError("invalid ef_search")
        c.execute("SELECT set_config('hnsw.ef_search',%s,true)",(str(ef),))
        t=perf_counter();c.execute(SQL,(v,));ids=[x[0] for x in c.fetchall()]
        return ids,(perf_counter()-t)*1000
def plan_nodes(node):
    return [node["Node Type"]]+[v for child in node.get("Plans",[]) for v in plan_nodes(child)]
def explain(conn,v,exact):
    with conn.cursor() as c:
        c.execute("SET LOCAL enable_indexscan="+("off" if exact else "on"))
        c.execute("SET LOCAL enable_bitmapscan="+("off" if exact else "on"))
        c.execute("SET LOCAL enable_seqscan="+("on" if exact else "off"))
        c.execute("EXPLAIN (FORMAT JSON) "+SQL,(v,))
        return plan_nodes(c.fetchone()[0][0]["Plan"])
def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PARENT_CI_DB")!="1":raise RuntimeError("disposable CI only")
    parser=argparse.ArgumentParser();parser.add_argument("--dimensions",type=int,choices=(256,1536),default=256);args=parser.parse_args()
    dims=args.dimensions
    rng=random.Random(14015);vectors=[vector([rng.uniform(-1,1) for _ in range(dims)]) for _ in range(10000)]
    qs=[vector([rng.uniform(-1,1) for _ in range(dims)]) for _ in range(12)]
    reports=[]
    with psycopg.connect(**ARGS) as conn:
        with conn.cursor() as c:
            c.execute("CREATE SCHEMA IF NOT EXISTS ax2_scale_ci")
            c.execute("DROP TABLE IF EXISTS ax2_scale_ci.vectors") # fixed disposable CI table only
            c.execute(f"CREATE TABLE ax2_scale_ci.vectors(id integer PRIMARY KEY,embedding extensions.vector({dims}))")
        conn.commit()
        inserted=0
        for n in (1000,10000):
            with conn.cursor() as c:
                c.execute("DROP INDEX IF EXISTS ax2_scale_ci.scale_hnsw")
                with c.copy("COPY ax2_scale_ci.vectors(id,embedding) FROM STDIN") as cp:
                    for i in range(inserted,n):cp.write_row((i,vectors[i]))
                c.execute("ANALYZE ax2_scale_ci.vectors")
                t=perf_counter()
                c.execute("CREATE INDEX scale_hnsw ON ax2_scale_ci.vectors USING hnsw (embedding extensions.vector_cosine_ops)")
                build_ms=(perf_counter()-t)*1000
            conn.commit();inserted=n
            results=[];sweep={ef:[] for ef in (20,40,80,160)}
            for i,v in enumerate(qs):
                times={};ids={}
                for exact in ((True,False) if i%2 else (False,True)):
                    with conn.transaction():ids[exact],times[exact]=query(conn,v,exact)
                if not (len(ids[True])==10 and len(set(ids[False]))==10):raise RuntimeError("CI DB verification failed: check 1")
                results.append({"exact_ms":times[True],"hnsw_ms":times[False],"recall":len(set(ids[True])&set(ids[False]))/10})
                for ef in ((20,40,80,160) if i%2 else (160,80,40,20)):
                    with conn.transaction():found,ms=query(conn,v,False,ef)
                    sweep[ef].append((len(set(ids[True])&set(found))/10,ms))
            with conn.transaction():exact_plan=explain(conn,qs[0],True)
            with conn.transaction():hnsw_plan=explain(conn,qs[0],False)
            if not ("Seq Scan" in exact_plan and "Index Scan" in hnsw_plan):raise RuntimeError("CI DB verification failed: check 2")
            def concurrent(v):
                t=perf_counter()
                with psycopg.connect(**ARGS) as worker:
                    with worker.transaction():ids,_=query(worker,v,False)
                return len(ids), (perf_counter()-t)*1000
            t=perf_counter()
            with ThreadPoolExecutor(max_workers=4) as pool:parallel=list(pool.map(concurrent,qs))
            parallel_wall_ms=(perf_counter()-t)*1000
            concurrency=[]
            for workers in (1,8):
                start=perf_counter()
                with ThreadPoolExecutor(max_workers=workers) as pool:sample=list(pool.map(concurrent,qs))
                if not (all(count==10 for count,_ in sample)):raise RuntimeError("CI DB verification failed: check 3")
                concurrency.append({"workers":workers,"requests":len(sample),"wall_ms":(perf_counter()-start)*1000,"median_ms":median(ms for _,ms in sample)})
            if not (all(count==10 for count,_ in parallel)):raise RuntimeError("CI DB verification failed: check 4")
            reports.append({"documents":n,"dimensions":dims,"queries":len(qs),"exact_ms_median":median(x["exact_ms"] for x in results),
                "hnsw_ms_median":median(x["hnsw_ms"] for x in results),"hnsw_recall_at10":mean(x["recall"] for x in results),
                "ef_search_sweep":{str(ef):{"recall_at10":mean(x[0] for x in items),"median_ms":median(x[1] for x in items)} for ef,items in sweep.items()},
                "concurrency_sweep":concurrency,"index_build_ms":build_ms,"exact_plan":exact_plan,"hnsw_plan":hnsw_plan,
                "parallel_workers":4,"parallel_requests":len(parallel),"parallel_wall_ms":parallel_wall_ms,
                "parallel_fresh_connection_ms_median":median(ms for _,ms in parallel)})
    report={"scope":"isolated synthetic scale/ANN comparison, not real embeddings or Supabase","results":reports,"promotion_allowed":False}
    Path("ci-vector-scale.json" if dims==256 else "ci-vector-scale-1536.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()

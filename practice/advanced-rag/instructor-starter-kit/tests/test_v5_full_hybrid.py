
from unittest.mock import MagicMock
import pytest
from scripts import personal_postgres as pg
from scripts.personal_ranking import select_personal, channel_weights

def row(id, channel, rank, content, similarity=None):
    return {"id":id,"channel":channel,"rank":rank,"query_index":0,
            "source":"fixture.pdf","page":1,"content":content,"similarity":similarity}

def test_lexical_only_candidate_can_be_retrieved():
    rows=[row("dense","vector",1,"general safety",.2),
          row("lexical","keyword",1,"VPN-01 error code")]
    result=select_personal(rows,["VPN-01"],"full_hybrid")
    assert [r["id"] for r in result]==["lexical","dense"]
    assert channel_weights("VPN-01")["keyword"]>channel_weights("VPN-01")["vector"]

def test_dense_keyword_duplicate_fused_once():
    rows=[row("both","vector",2,"ladder",.5),row("both","keyword",1,"ladder"),
          row("dense","vector",1,"ladder safety",.6)]
    result=select_personal(rows,["ladder"],"full_hybrid")
    assert [r["id"] for r in result]==["both","dense"]
    assert result[0]["similarity"]==.5

def test_filtered_full_hybrid_drops_weak_dense_without_terms():
    rows=[row("weak","vector",1,"unrelated",.01),row("strong","vector",2,"related",.99)]
    assert [r["id"] for r in select_personal(rows,["?"],"full_hybrid_filtered")]==["strong"]

def test_lexical_sql_bound_parameters_and_no_blank_queries():
    conn=MagicMock()
    cur=conn.cursor.return_value.__enter__.return_value
    cur.fetchall.return_value=[{"id":"a","source":"fixture.pdf","page":1,
                                "content":"ladder","keyword_score":1.2}]
    result=pg._lexical_on(conn,"ax2_test",[[],["ladder"]],4)
    cur.execute.assert_called_once()
    statement,params=cur.execute.call_args.args
    assert params==(["ladder"],4)
    assert '"ax2_test".poc_chunks' in statement.as_string()
    assert result[0]["query_index"]==1
    assert result[0]["channel"]=="keyword"

def test_lexical_input_validation_before_db():
    conn=MagicMock()
    with pytest.raises(ValueError):
        pg._lexical_on(conn,"ax2_test",[["bad;query"]],4)
    conn.cursor.assert_not_called()

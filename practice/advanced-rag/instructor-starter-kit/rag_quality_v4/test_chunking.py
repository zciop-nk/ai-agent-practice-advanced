import unittest
from .chunking import spans, build_chunks, contained_tails, expand_parents
from .benchmark import contains
from .cases import CASES

class ChunkTests(unittest.TestCase):
    def test_no_tail_when_full_page_fits(self):
        self.assertEqual(len(spans('가'*674,800,160)),1)
    def test_no_tail_when_last_window_reaches_end(self):
        self.assertEqual([(s.start,s.end) for s in spans('가'*674,400,80)],[(0,400),(320,674)])
    def test_coverage_and_bounds(self):
        for text in ('가'*1500,'제목\n문장 하나. 문장 둘.\n\n목록\n'+ '긴 문장 '*100,'  \n가나 다라 \n'*30):
            for mode in (False,True):
                for size,overlap in ((20,0),(20,4),(20,19),(100,20)):
                    ss=spans(text,size,overlap,boundary=mode)
                    self.assertTrue(all(0<=s.start<s.end<=len(text) and s.end-s.start<=size for s in ss))
                    self.assertTrue(all(a.start<b.start for a,b in zip(ss,ss[1:])))
                    covered={i for s in ss for i in range(s.start,s.end)}
                    self.assertTrue(all(c.isspace() or i in covered for i,c in enumerate(text)))
    def test_prefers_sentence_boundary(self):
        text='문장 하나입니다. 문장 둘입니다. 마지막 문장입니다.'
        ss=spans(text,16,2,boundary=True)
        self.assertTrue(text[:ss[0].end].endswith('.'))
    def test_invalid_config(self):
        for size,overlap in ((0,0),(10,10),(10,-1)):
            with self.assertRaises(ValueError): spans('text',size,overlap)
    def test_empty(self): self.assertEqual(spans(' \n',10,2),[])
    def test_parent_expand_and_dedup(self):
        text='가나다 라마바. 사아자 차카타. 파하.'
        rows,parents=build_chunks([(1,text)],'sha','doc',size=10,overlap=2,strategy='parent_child')
        self.assertGreater(len(rows),1)
        result=expand_parents(rows,rows,parents,max_chars=100)
        self.assertEqual(len(result),1); self.assertEqual(result[0]['content'],text)
        self.assertEqual(len(parents),1)
    def test_parent_budget(self):
        rows,parents=build_chunks([(1,'가나다 라마바 사아자 차카타')],'sha','doc',size=7,overlap=1,strategy='parent_child')
        result=expand_parents(rows,rows,parents,max_chars=7)
        self.assertLessEqual(sum(len(r['content']) for r in result),7)
        self.assertTrue(result)
    def test_ids_and_offsets(self):
        text='가나다 라마바 사아자 차카타'
        a,_=build_chunks([(1,text)],'sha','doc',size=7,overlap=1,strategy='fixed')
        b,_=build_chunks([(1,text)],'sha','doc',size=7,overlap=1,strategy='boundary')
        self.assertFalse(set(r['id'] for r in a)&set(r['id'] for r in b))
        self.assertTrue(all(r['content']==text[r['start']:r['end']].strip() for r in a+b))
    def test_contained_tails(self):
        self.assertEqual(contained_tails([{'page':1,'content':'abcde'},{'page':1,'content':'cde'},{'page':2,'content':'cde'}]),1)
    def test_fact_metrics(self):
        self.assertTrue(contains([{'page':1,'content':'A nchorage'}],1,'Anchorage'))
        self.assertFalse(contains([{'page':2,'content':'Anchorage'}],1,'Anchorage'))
        self.assertEqual(sum(len(c[3]) for c in CASES),17)
        self.assertEqual(sum(bool(c[2]) for c in CASES),13)
        self.assertEqual(len(CASES),15)

if __name__=='__main__': unittest.main()

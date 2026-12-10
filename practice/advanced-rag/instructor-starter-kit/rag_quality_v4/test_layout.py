import unittest
from .layout import repair_dropcaps, matched_region

class LayoutTests(unittest.TestCase):
    def test_geometry_note_required(self):
        text="A nchorage"
        self.assertEqual(repair_dropcaps(text,[]),(text,[]))
    def test_unique_confirmed_edit(self):
        text="A nchorage / C onnector"
        notes=["DROP_CAP_SPLIT: large 'A' (20.0pt) before 'nchorage' (10.0pt)",
               "DROP_CAP_SPLIT: large 'C' (20.0pt) before 'onnector' (10.0pt)"]
        new,edits=repair_dropcaps(text,notes)
        self.assertEqual(new,"Anchorage / Connector")
        self.assertEqual(len(edits),2)
        self.assertTrue(all(text[e["start"]:e["end"]]==e["before"] for e in edits))
    def test_ambiguous_unchanged(self):
        text="A nchorage A nchorage"
        self.assertEqual(repair_dropcaps(text,["DROP_CAP_SPLIT: large 'A' (20pt) before 'nchorage' (10pt)"]),(text,[]))
    def test_unique_native_line_provenance(self):
        a={"text":"A nchorage","bbox_pdf":[1,2,3,4]}
        self.assertEqual(matched_region("Anchorage",[a]),[1,2,3,4])
        self.assertIsNone(matched_region("Anchorage",[a,a]))
        self.assertIsNone(matched_region("Connector",[a]))

    def test_possible_parallel_regions_are_diagnostic_only(self):
        from .layout import review_geometry
        r=review_geometry({"status":"OK","backtracks":1,"regions":[{"bbox_pdf":[0,100,50,110]},{"bbox_pdf":[100,100,150,110]},{"bbox_pdf":[0,80,50,90]},{"bbox_pdf":[100,80,150,90]}]})
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
        self.assertTrue(r["possible_separated_columns"])
        self.assertEqual(review_geometry({"status":"INDEX_MISMATCH","regions":[]})["status"],"UNAVAILABLE")

import unittest
from unittest.mock import patch
from scripts import personal_postgres as pg
from api.index import retrieve

class PersonalPostgresTests(unittest.TestCase):
    def test_config_requires_personal_role(self):
        with patch.dict("os.environ",{"DB_SCHEMA":"public","DB_USER":"postgres"},clear=True):
            with self.assertRaises(ValueError): pg.config()
    def test_vector(self):
        self.assertEqual(len(pg.vector_literal([1]+[0]*1535).split(",")),1536)
        for v in ([1], [0]*1536, [float("nan")]*1536):
            with self.assertRaises(ValueError): pg.vector_literal(v)
    def test_mode_rejects_hybrid(self):
        with patch.dict("os.environ",{"RAG_DATA_MODE":"hybrid"},clear=True):
            with self.assertRaises(ValueError): pg.validate_mode()
    def test_mock_no_db(self):
        with patch.dict("os.environ",{"RAG_DB_BACKEND":"postgres"}), patch.object(pg,"preflight",side_effect=AssertionError):
            self.assertEqual(retrieve({"live":False}),{"evidence":[]})
    def test_preflight_blocks_before_embedding(self):
        with patch.dict("os.environ",{"RAG_DB_BACKEND":"postgres"}), patch.object(pg,"preflight",side_effect=ValueError), patch("langchain_openai.OpenAIEmbeddings") as embed:
            with self.assertRaises(ValueError): retrieve({"live":True,"question":"test"})
            embed.assert_not_called()

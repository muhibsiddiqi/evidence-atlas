import unittest,tempfile,pathlib
from fastapi.testclient import TestClient
from app.main import create_app
from app.core import split_text
from app.evaluate import evaluate
class AtlasTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.client=TestClient(create_app(pathlib.Path(self.tmp.name)/"data.db"))
    def tearDown(self): self.tmp.cleanup()
    def test_index_answer_delete(self):
        d={"title":"Support","text":"Premium service requests must be acknowledged within ten minutes."}
        self.assertEqual(self.client.post("/api/documents",json=d).status_code,201)
        self.assertEqual(self.client.post("/api/documents",json=d).status_code,409)
        response=self.client.post("/api/ask",json={"query":"How soon must premium service requests be acknowledged?"}).json()
        self.assertFalse(response["abstained"]);self.assertIn("ten minutes",response["answer"])
        self.assertEqual(response["citations"][0]["title"],"Support")
        item=self.client.get("/api/documents").json()[0]
        self.client.delete("/api/documents/"+str(item["id"]))
        self.assertTrue(self.client.post("/api/ask",json={"query":"premium service"}).json()["abstained"])
    def test_demo_and_benchmark(self):
        self.assertEqual(self.client.post("/api/demo").json()["added"],5)
        self.assertEqual(self.client.post("/api/demo").json()["added"],0)
        e=evaluate();self.assertGreaterEqual(e["recall_at_3"],.8);self.assertGreaterEqual(e["answer_match_rate"],.8)
    def test_validation(self):
        self.assertEqual(self.client.post("/api/documents",json={"title":"bad","pdf_base64":"X!"}).status_code,422)
        self.assertEqual(self.client.post("/api/documents",json={"title":"bad","text":"   "}).status_code,422)
        self.assertEqual(len(split_text("word "*200,100,20)),3)
if __name__=="__main__":unittest.main()

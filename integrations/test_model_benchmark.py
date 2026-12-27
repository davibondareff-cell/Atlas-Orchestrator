import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from model_benchmark import summarize

class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.suite=json.loads((Path(__file__).resolve().parents[1]/"docs/model-benchmark.json").read_text())
    def test_unavailable_not_scored(self):
        result=summarize(self.suite,[{"case":"physics","engine":"Example","status":"unavailable","reason":"no access"}])
        self.assertNotIn("human_mean",result["records"][0])
    def test_rendered_metrics_and_ratings(self):
        record={"case":"physics","engine":"Example","status":"rendered","file":"local.mp4","reviewer":"test",
                "ratings":{c:4 for c in self.suite["criteria"]}}
        with patch("model_benchmark.inspect",return_value={"duration":5}):
            row=summarize(self.suite,[record])["records"][0]
            self.assertTrue(row["duration_in_tolerance"])
            self.assertEqual(row["human_mean"],4)
        with self.assertRaises(ValueError):
            summarize(self.suite,[{**record,"case":"identity"}])
    def test_duplicate(self):
        r={"case":"physics","engine":"Example","status":"not_run"}
        with self.assertRaises(ValueError):summarize(self.suite,[r,r])
if __name__=="__main__":unittest.main()

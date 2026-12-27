import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from references import analyze, linked_reference, Library, storyboard, TEMPLATES


class ReferenceTests(unittest.TestCase):
    def test_reference_link_is_not_analyzed(self):
        card = linked_reference("Trailer reference","https://example.com/video")
        self.assertEqual(card["status"],"not_analyzed")
        self.assertEqual(card["shots"],[])
        with self.assertRaises(ValueError):
            linked_reference("bad","file:///tmp/media")

    def test_memory_and_templates(self):
        with tempfile.TemporaryDirectory() as t:
            db=Path(t)/"cards.db"
            lib=Library(db)
            lib.save(linked_reference("Fantasy trailer","https://example.com/video"))
            self.assertEqual(len(lib.search("fantasy")),1)
            lib.remember("lighting","warm, soft light")
            first=storyboard("Original mage", "hero", lib.preferences())
            lib.remember("lighting","purple rim light")
            lib.close()
            lib=Library(db)
            for template in TEMPLATES:
                plan=storyboard("Original mage",template,lib.preferences(),"Wan")
                self.assertIn("purple rim light",plan["shots"][0]["prompt"])
                self.assertNotIn("warm, soft light",plan["shots"][0]["prompt"])
                self.assertEqual(sum(s["duration"] for s in plan["shots"]),plan["duration_target"])
            self.assertIn("warm, soft light",first["shots"][0]["prompt"])
            lib.close()

    def test_permission(self):
        with self.assertRaises(ValueError):
            analyze("missing.mp4","clip","unknown")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_real_cut_and_color(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"test.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=black:s=320x180:r=24:d=2",
                            "-f","lavfi","-i","color=c=white:s=320x180:r=24:d=2",
                            "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0[v]","-map","[v]",
                            "-c:v","libx264","-threads","1",str(path)],check=True)
            card=analyze(path,"Synthetic two-shot test","own")
            self.assertEqual(len(card["shots"]),2)
            self.assertAlmostEqual(card["shots"][0]["end"],2,delta=.1)
            self.assertLess(card["shots"][0]["mean_luma"],30)
            self.assertGreater(card["shots"][1]["mean_luma"],220)
            self.assertNotIn(str(path),str(card))
            self.assertTrue(path.exists())

if __name__=="__main__":
    unittest.main()

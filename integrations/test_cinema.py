import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from cinema import render, build_filters

class CinemaTests(unittest.TestCase):
    def test_filters(self):
        for fmt, size in [("film",(1920,1080)), ("vertical",(1080,1920)), ("square",(1080,1080))]:
            filters, dims = build_filters(fmt, "cinema", denoise=True, sharpen=True, stabilize=True)
            self.assertEqual(dims, size)
            self.assertIn("deshake",filters)
            self.assertTrue(filters.endswith("format=yuv420p"))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_real_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "source.mp4"
            subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i",
                            "testsrc2=size=320x180:rate=24","-t","0.5","-c:v","libx264",
                            "-threads","1",str(clip)], check=True)
            for fmt in ("vertical","film","square"):
                path = root / (fmt + ".mp4")
                result = render(clip,path,profile=fmt,grade="cinema",preview=True,
                                framing="fill",denoise=True,sharpen=True,stabilize=True)
                self.assertEqual(result["streams"][0]["codec_name"],"h264")
                self.assertTrue(path.is_file())
                with self.assertRaises(ValueError):
                    render(clip,path)
            self.assertTrue(clip.is_file())

if __name__ == "__main__":
    unittest.main()

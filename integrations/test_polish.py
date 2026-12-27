import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from polish import inspect,compare,finish,events

class PolishTests(unittest.TestCase):
    def test_event_parser(self):
        self.assertEqual(events("freeze_start: 1\nfreeze_end: 2","freeze",3),[{"type":"freeze","start":1.0,"end":2.0}])
        self.assertEqual(events("silence_start: 1","silence",3)[0]["end"],3)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_actual_report_and_render(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.mp4";out=Path(d)/"polished.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=black:size=160x90:rate=24:duration=1.5",
                "-f","lavfi","-i","testsrc2=size=160x90:rate=24:duration=1.5",
                "-f","lavfi","-i","anullsrc=r=48000:cl=stereo",
                "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0[v]","-map","[v]","-map","2:a",
                "-t","3","-c:v","libx264","-c:a","aac","-threads","1",str(src)],check=True)
            report=inspect(src)
            self.assertTrue(report["complete"])
            self.assertTrue(report["has_audio"])
            types={x["type"] for x in report["review_intervals"]}
            self.assertTrue({"black","freeze","silence"}.issubset(types),report)
            self.assertEqual(compare(src,src)["ssim"],1.0)
            result=finish(src,out,deband=True,deflicker=True,normalize=True)
            self.assertTrue(out.exists())
            self.assertTrue(src.exists())
            self.assertEqual(result["report"]["video"]["codec_name"],"h264")
            with self.assertRaises(ValueError):finish(src,out)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_interpolation_and_scale(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.mp4";out=Path(d)/"fps.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=160x90:rate=24:duration=1.5","-c:v","libx264","-threads","1",str(src)],check=True)
            result=finish(src,out,fps=30)
            self.assertEqual(result["report"]["video"]["avg_frame_rate"],"30/1")
            scaled=finish(src,Path(d)/"scaled.mp4",height=720)
            self.assertEqual(scaled["report"]["video"]["height"],720)

if __name__=="__main__":unittest.main()

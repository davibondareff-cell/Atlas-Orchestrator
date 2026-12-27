import copy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from director import review
from montage import montage,composite

def sample():
    a={"location":"arena","costume":"armor","prop":"staff"}
    b={**a,"prop":"raised staff"}
    return {"characters":{"hero":"original design"},"shots":[
        {"id":"A","scene":"arena","seconds":2,"purpose":"establish hero","action":"raises staff","camera":"wide","axis":"left-to-right","before":{"hero":a},"after":{"hero":b},"change_reason":{"hero":"raises staff"}},
        {"id":"B","scene":"arena","seconds":2,"purpose":"show reaction","action":"holds stance","camera":"close","axis":"left-to-right","before":{"hero":b},"after":{"hero":b}}]}

class DirectorTests(unittest.TestCase):
    def test_continuity(self):
        d=sample();r=review(d)
        self.assertEqual(r["issues"],[])
        self.assertEqual(r["shots"][1]["depends_on"],["A"])
        d=copy.deepcopy(d)
        d["shots"][1]["before"]["hero"]={**d["shots"][1]["before"]["hero"],"costume":"cape"}
        d["shots"][1]["axis"]="right-to-left"
        d["shots"][1]["scene"]="roof"
        codes={i["code"] for i in review(d)["issues"]}
        self.assertTrue({"continuity_jump","axis_reverse","scene_jump"}.issubset(codes))
        d["shots"][1]["bridge"]="Deliberate time jump and re-establishing shot"
        self.assertNotIn("continuity_jump",{i["code"] for i in review(d)["issues"]})

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_real_montage(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for i,color in enumerate(["red","blue"]):
                subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i",f"testsrc2=size=160x90:rate=24:duration=2",
                  "-c:v","libx264","-threads","1",str(root/f"{i}.mp4")],check=True)
            result=montage({"width":320,"height":180,"fps":24,"clips":[
                {"file":str(root/"0.mp4"),"in":.25,"out":1.25,"speed":.5,"zoom":1.0,"zoom_end":1.2},
                {"file":str(root/"1.mp4"),"out":1,"transition":.25},
                {"file":str(root/"1.mp4"),"out":.5}]},root/"montage.mp4")
            self.assertAlmostEqual(result["duration"],3.25,delta=.25)
            self.assertEqual(result["clips"],3)
            self.assertTrue((root/"0.mp4").exists())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_chroma(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);fg=root/"fg.mp4";bg=root/"bg.png";out=root/"out.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=0x00ff00:size=160x90:rate=24:duration=1","-vf","drawbox=x=55:y=20:w=50:h=50:color=red:t=fill","-c:v","libx264","-threads","1",str(fg)],check=True)
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=blue:size=160x90","-frames:v","1","-threads","1",str(bg)],check=True)
            result=composite(fg,bg,out)
            self.assertAlmostEqual(result["duration"],1,delta=.2)
            self.assertTrue(out.exists())

if __name__=="__main__":unittest.main()

"""Local cinematic reference cards and original storyboard templates.

No network requests, media copies or model training. FFmpeg measures cuts
and low-resolution color/motion statistics on explicitly authorized clips.
"""
import argparse
import json
import math
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

MAX_SECONDS = 120
SAMPLE_W, SAMPLE_H, SAMPLE_FPS = 64, 36, 2
PERMISSIONS = {"own", "authorized", "public-domain"}
PREF_KEYS = {"style", "camera", "lighting", "rhythm", "vfx", "continuity", "constraints"}
TEMPLATES = {
    "hero": [("Reveal environment", "wide establishing", 4),
             ("Introduce hero", "medium low-angle push-in", 4),
             ("Reveal signature ability", "close-up then wider frame", 5),
             ("Hold final silhouette", "wide hero composition", 3)],
    "transformation": [("Establish character identity", "medium static", 3),
                       ("Build anticipation", "close-up gentle push-in", 4),
                       ("Show change progressively", "medium tracking", 5),
                       ("Reveal completed form", "wide low angle", 4)],
    "battle": [("Establish spatial geography", "wide", 4),
               ("Anticipation and preparation", "medium side angle", 3),
               ("Action and reaction", "tracking wide", 5),
               ("Resolve impact and aftermath", "medium then hold", 4)],
    "trailer": [("Establish world and stakes", "wide aerial or ground-level", 5),
                ("Introduce central character", "medium", 4),
                ("Escalate action", "three-quarter tracking", 5),
                ("Resolve with a dramatic image", "close-up to wide", 4)],
    "anime": [("Set scene and time", "wide establishing", 4),
              ("Establish character performance", "medium eye-level", 5),
              ("Develop action or dialogue", "alternating medium and close", 6),
              ("Show consequence", "reaction close-up", 4)],
    "short": [("Establish setting", "wide establishing", 5),
              ("Introduce conflict", "medium", 6),
              ("Escalate and clarify choice", "moving medium", 7),
              ("Resolve action", "close-up", 5),
              ("Hold aftermath", "wide", 4)],
    "social": [("Immediate visual hook", "close-up", 2),
               ("Show key action", "medium tracking", 5),
               ("Deliver payoff", "wide or close-up", 4)],
}


def _run(args, timeout=120):
    result = subprocess.run(args, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} exited {result.returncode}: "
                           + result.stderr.decode("utf-8", "replace")[-1000:])
    return result


def linked_reference(title, url):
    u = urlsplit(url)
    if u.scheme not in {"https", "http"} or not u.hostname or u.username or u.password:
        raise ValueError("Use a public reference URL without credentials")
    return {"id": uuid4().hex, "title": title.strip(), "source": "link",
            "url": url, "status": "not_analyzed", "shots": []}


def _shot_stats(samples, start, end):
    selected = [frame for time, frame in samples if start <= time < end]
    if not selected:
        return {"samples": 0, "mean_rgb": None, "mean_luma": None,
                "frame_change": None}
    totals = [sum(f[i::3]) for f in selected for i in range(3)]
    denom = len(selected) * SAMPLE_W * SAMPLE_H
    rgb = [round(sum(totals[i::3]) / denom) for i in range(3)]
    changes = [sum(abs(a-b) for a,b in zip(prev,cur)) / (255*len(cur))
               for prev,cur in zip(selected,selected[1:])]
    return {"samples": len(selected), "mean_rgb": rgb,
            "mean_luma": round(sum(a*b for a,b in zip(rgb,(.2126,.7152,.0722))),1),
            "frame_change": round(sum(changes)/len(changes),4) if changes else None}


def analyze(path, title, permission, threshold=.32):
    if permission not in PERMISSIONS:
        raise ValueError("Explicit permission is required for media analysis")
    if not .1 <= threshold <= .9:
        raise ValueError("Threshold must be between 0.1 and 0.9")
    path = Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in {".mp4",".mov",".mkv",".webm",".avi"}:
        raise ValueError("Use an existing authorized local video")
    ff, probe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ff or not probe:
        raise RuntimeError("FFmpeg and FFprobe are required")
    info = json.loads(_run([probe,"-v","error","-protocol_whitelist","file,pipe",
                            "-select_streams","v:0","-show_entries",
                            "stream=width,height:format=duration","-of","json",str(path)]).stdout)
    duration = float(info["format"]["duration"])
    if not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
        raise ValueError(f"Use a reference clip of at most {MAX_SECONDS} seconds")
    source = [ff,"-hide_banner","-nostdin","-protocol_whitelist","file,pipe",
              "-threads","2","-i",str(path),"-map","0:v:0","-an","-sn","-dn",
              "-filter_threads","1"]
    cuts = _run(source+["-vf",f"scale=320:-2,select=gt(scene\\,{threshold:.3f}),showinfo",
                        "-f","null","-"]).stderr.decode("utf-8","replace")
    timestamps = [float(x) for x in re.findall(r"pts_time:([0-9.]+)",cuts)]
    boundaries = [0.0]
    for time in sorted(set(timestamps)):
        if time - boundaries[-1] >= .2 and duration-time >= .2:
            boundaries.append(round(time,3))
    boundaries.append(round(duration,3))
    raw = _run(source+["-v","error","-vf",f"fps={SAMPLE_FPS},scale={SAMPLE_W}:{SAMPLE_H}",
                        "-pix_fmt","rgb24","-f","rawvideo","pipe:1"]).stdout
    size = SAMPLE_W*SAMPLE_H*3
    samples = [(i//size/SAMPLE_FPS,raw[i:i+size]) for i in range(0,len(raw)-size+1,size)]
    shots = [{"start":a,"end":b,"duration":round(b-a,3),**_shot_stats(samples,a,b)}
             for a,b in zip(boundaries,boundaries[1:])]
    return {"id":uuid4().hex,"title":title.strip(),"source":"local",
            "permission":permission,"status":"analyzed","duration":duration,
            "dimensions":[info["streams"][0]["width"],info["streams"][0]["height"]],
            "method":{"cut_threshold":threshold,"sample_fps":SAMPLE_FPS,
                      "limitations":"Hard-cut estimates; frame change is not camera tracking or semantic recognition."},
            "shots":shots}


class Library:
    def __init__(self, database):
        path = Path(database).expanduser()
        path.parent.mkdir(parents=True,exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY, title TEXT NOT NULL, data TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)

    def close(self):
        self.db.close()

    def save(self, card):
        if not card.get("title") or card.get("status") not in {"analyzed","not_analyzed"}:
            raise ValueError("Reference title and valid status required")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO cards VALUES (?,?,?)",
                            (card["id"],card["title"],json.dumps(card,ensure_ascii=False)))

    def search(self, query=""):
        rows = self.db.execute("SELECT data FROM cards WHERE instr(lower(title),lower(?))>0 ORDER BY title LIMIT 100",
                               (query,)) if query else self.db.execute("SELECT data FROM cards ORDER BY title LIMIT 100")
        return [json.loads(row[0]) for row in rows]

    def remember(self,key,value):
        if key not in PREF_KEYS or not value.strip() or len(value)>2000:
            raise ValueError("Invalid preference key or value")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)",(key,value.strip()))

    def preferences(self):
        return dict(self.db.execute("SELECT key,value FROM preferences ORDER BY key"))


def storyboard(idea, template, prefs=None, model="Universal"):
    idea = idea.strip()
    if not idea:
        raise ValueError("Describe an original project")
    prefs = prefs or {}
    direction = "; ".join(f"{k}: {v}" for k,v in sorted(prefs.items()) if k in PREF_KEYS)
    shots = []
    pos = 0
    for goal,camera,seconds in TEMPLATES[template]:
        prompt = (f"Original project: {idea}. Shot intent: {goal}. Camera: {camera}. "
                  f"Duration target: {seconds} seconds. Preserve character identity, spatial continuity "
                  "and consistent lighting. ")
        if direction:
            prompt += f"User preferences: {direction}. "
        prompt += f"Target profile: {model}. Verify the provider's actual duration and controls."
        shots.append({"start":pos,"duration":seconds,"intent":goal,"camera":camera,"prompt":prompt})
        pos += seconds
    return {"schema":"atlas-motion/storyboard@1","idea":idea,"template":template,
            "model":model,"duration_target":pos,"preferences":prefs,"shots":shots,
            "method":"Deterministic original storyboard; edit before generation."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default=str(Path.home()/".atlas-motion"/"references.sqlite3"))
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("analyze");a.add_argument("path");a.add_argument("--title",required=True);a.add_argument("--permission",required=True,choices=sorted(PERMISSIONS))
    l=sub.add_parser("link");l.add_argument("url");l.add_argument("--title",required=True)
    s=sub.add_parser("search");s.add_argument("query",nargs="?",default="")
    r=sub.add_parser("remember");r.add_argument("key",choices=sorted(PREF_KEYS));r.add_argument("value")
    b=sub.add_parser("storyboard");b.add_argument("idea");b.add_argument("--template",choices=TEMPLATES,required=True);b.add_argument("--model",default="Universal")
    args=p.parse_args()
    lib=Library(args.db)
    try:
        if args.command=="analyze":
            result=analyze(args.path,args.title,args.permission);lib.save(result)
        elif args.command=="link":
            result=linked_reference(args.title,args.url);lib.save(result)
        elif args.command=="search":
            result=lib.search(args.query)
        elif args.command=="remember":
            lib.remember(args.key,args.value);result=lib.preferences()
        else:
            result=storyboard(args.idea,args.template,lib.preferences(),args.model)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        lib.close()


if __name__=="__main__":
    main()

"""Offline video quality reports and optional, non-destructive finishing."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

EXTENSIONS={".mp4",".mov",".mkv",".webm",".avi"}


def media(path):
    p=Path(path).resolve()
    if not p.is_file() or p.suffix.lower() not in EXTENSIONS:
        raise ValueError("Choose an existing local video")
    return p


def run(name,args,timeout=180):
    exe=shutil.which(name)
    if not exe:
        raise RuntimeError(f"{name} unavailable")
    r=subprocess.run([exe,*args],capture_output=True,text=True,encoding="utf-8",
                     errors="replace",timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"{name} failed: {r.stderr[-900:]}")
    return r


def probe(path):
    return json.loads(run("ffprobe",["-v","error","-protocol_whitelist","file,pipe",
        "-show_entries","stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt,color_transfer,color_space,color_primaries,color_range:format=duration",
        "-of","json",str(path)],30).stdout)


def video_stream(info):
    return next((s for s in info["streams"] if s.get("codec_type")=="video"),None)


def duration(info):
    value=float(info["format"]["duration"])
    if not math.isfinite(value) or value<=0:
        raise ValueError("Invalid media duration")
    return value


def ff_input(path):
    return ["-hide_banner","-nostdin","-protocol_whitelist","file,pipe","-threads","2","-i",str(path)]


def events(log, kind, end):
    if kind=="black":
        return [{"type":kind,"start":float(a),"end":float(b)} for a,b in
                re.findall(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)",log)]
    found=[]
    start=None
    for label,t in re.findall(rf"({kind}_start|{kind}_end)[:=]\s*([0-9.]+)",log):
        if label.endswith("_start"):
            start=float(t)
        elif start is not None:
            found.append({"type":kind,"start":start,"end":min(float(t),end)})
            start=None
    if start is not None:
        found.append({"type":kind,"start":start,"end":end})
    return found


def inspect(path,max_seconds=120):
    if not 1<=max_seconds<=600:
        raise ValueError("Inspection window must be 1..600 seconds")
    path=media(path);info=probe(path);v=video_stream(info)
    if v is None:
        raise ValueError("Video stream required")
    length=duration(info);window=min(length,max_seconds)
    scan=run("ffmpeg",ff_input(path)+["-t",str(window),"-map","0:v:0","-an","-sn","-dn",
        "-filter_threads","1","-vf","scale=320:-2,blackdetect=d=0.35:pix_th=0.10,freezedetect=n=-60dB:d=0.8",
        "-f","null","-"]).stderr
    warnings=events(scan,"black",window)+events(scan,"freeze",window)
    audio=any(s.get("codec_type")=="audio" for s in info["streams"])
    loudness=None
    if audio:
        logr=run("ffmpeg",ff_input(path)+["-t",str(window),"-map","0:a:0","-vn","-sn","-dn",
            "-af","silencedetect=n=-50dB:d=0.5,loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f","null","-"]).stderr
        warnings+=events(logr,"silence",window)
        match=re.search(r'{\s*"input_i"\s*:[\s\S]*?}',logr)
        if match:
            values=json.loads(match.group(0))
            loudness={k:values.get(k) for k in ("input_i","input_tp","input_lra","input_thresh")}
    warnings.sort(key=lambda a:(a["start"],a["type"]))
    return {"schema":"atlas-motion/quality@1","duration":length,"inspected_seconds":window,
            "complete":window==length,"video":v,"has_audio":audio,"loudness":loudness,
            "review_intervals":warnings,
            "note":"Potential issues only; intentional black frames, freezes and silence are valid artistic choices."}


def compare(reference,candidate,max_seconds=30):
    if not 1<=max_seconds<=120:
        raise ValueError("Comparison window must be 1..120 seconds")
    a,b=media(reference),media(candidate);pa,pb=probe(a),probe(b)
    va,vb=video_stream(pa),video_stream(pb)
    if not va or not vb:
        raise ValueError("Both files need video")
    keys=["width","height","avg_frame_rate"]
    if any(va.get(k)!=vb.get(k) for k in keys) or abs(duration(pa)-duration(pb))>.1:
        raise ValueError("Use aligned videos with identical resolution, FPS and duration")
    window=min(duration(pa),duration(pb),max_seconds)
    result={}
    for metric,pattern in [("ssim",r"All:([0-9.]+)"),("psnr",r"average:([0-9.]+|inf)")]:
        log=run("ffmpeg",ff_input(a)+["-i",str(b),"-t",str(window),
            "-filter_complex_threads","1","-lavfi",f"[0:v:0]setpts=PTS-STARTPTS[a];[1:v:0]setpts=PTS-STARTPTS[b];[a][b]{metric}=shortest=1[out]",
            "-map","[out]","-an","-f","null","-"]).stderr
        found=re.findall(pattern,log)
        if not found: raise RuntimeError(f"{metric} metric unavailable")
        result[metric]="infinite" if found[-1]=="inf" else float(found[-1])
    return {"schema":"atlas-motion/compare@1","compared_seconds":window,**result,
            "note":"Only aligned encodes of the same content are comparable. Metrics do not establish cinematic quality or identity consistency."}


def finish(source,destination,deband=False,deflicker=False,height=None,fps=None,normalize=False):
    source=media(source);destination=Path(destination).resolve()
    if destination.exists() or destination.suffix.lower()!=".mp4" or not destination.parent.is_dir():
        raise ValueError("Choose a new MP4 file in an existing directory")
    p=probe(source);v=video_stream(p)
    if not v: raise ValueError("Video required")
    if v.get("color_transfer") in {"smpte2084","arib-std-b67"}:
        raise ValueError("HDR requires a dedicated color-managed workflow")
    filters=[]
    if deflicker: filters.append("deflicker=size=5:mode=am")
    if deband: filters.append("deband=1thr=0.008:2thr=0.008:3thr=0.008:4thr=0.008")
    if height:
        if height not in {720,1080,1440,2160}: raise ValueError("Unsupported height")
        filters.append(f"scale=-2:{height}:flags=lanczos")
    else:
        filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")
    if fps:
        if fps not in {30,48,60}: raise ValueError("Unsupported FPS")
        rate=Fraction(v["avg_frame_rate"])
        if rate>=fps: raise ValueError("Interpolation requires target FPS above source")
        filters.append(f"minterpolate=fps={fps}:mi_mode=mci:scd=fdiff")
    filters.append("format=yuv420p")
    with tempfile.TemporaryDirectory(prefix=".atlas-polish-",dir=destination.parent) as tmp:
        out=Path(tmp)/"finished.mp4"
        cmd=ff_input(source)+["-map","0:v:0","-map","0:a:0?","-filter_threads","1","-vf",",".join(filters),
            "-c:v","libx264","-preset","veryfast","-crf","18","-threads","2","-c:a","aac","-b:a","192k"]
        for key,option in [("color_space","-colorspace"),("color_primaries","-color_primaries"),
                           ("color_transfer","-color_trc"),("color_range","-color_range")]:
            if v.get(key) not in (None,"unknown","reserved","unspecified"):
                cmd += [option,v[key]]
        if normalize and any(s.get("codec_type")=="audio" for s in p["streams"]):
            cmd += ["-af","loudnorm=I=-16:TP=-1.5:LRA=11"]
        cmd+=["-map_metadata","-1","-map_chapters","-1","-movflags","+faststart",str(out)]
        run("ffmpeg",cmd,3600)
        report=inspect(out)
        # Temporal interpolation may trim end frames; do not silently accept a substantial loss.
        if abs(report["duration"]-duration(p))>max(.2,2/float(Fraction(v["avg_frame_rate"]))):
            raise RuntimeError("Finishing changed duration beyond tolerance")
        os.link(out,destination)
    return {"output":str(destination),"filters":filters,"report":report,
            "note":"Lanczos resampling is conventional scaling, not AI detail recovery."}


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="command",required=True)
    a=s.add_parser("inspect");a.add_argument("path");a.add_argument("--max-seconds",type=int,default=120)
    b=s.add_parser("compare");b.add_argument("reference");b.add_argument("candidate");b.add_argument("--max-seconds",type=int,default=30)
    f=s.add_parser("finish");f.add_argument("source");f.add_argument("destination")
    for flag in ["deband","deflicker","normalize"]:f.add_argument("--"+flag,action="store_true")
    f.add_argument("--height",type=int,choices=[720,1080,1440,2160]);f.add_argument("--fps",type=int,choices=[30,48,60])
    d=vars(p.parse_args());cmd=d.pop("command")
    try: print(json.dumps({"inspect":inspect,"compare":compare,"finish":finish}[cmd](**d),indent=2,ensure_ascii=False))
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:p.exit(1,f"Quality operation failed: {exc}\n")

if __name__=="__main__":main()

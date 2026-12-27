"""Local shot trim, zoom, slow-motion, cuts/dissolves and chroma compositing."""
import argparse
import json
import math
import os
import tempfile
from pathlib import Path
from polish import media,probe,duration,video_stream,run,ff_input

def finite(value,lo,hi):
    return isinstance(value,(float,int)) and not isinstance(value,bool) and math.isfinite(value) and lo<=value<=hi

def output_path(path):
    p=Path(path).resolve()
    if p.suffix.lower()!=".mp4" or p.exists() or not p.parent.is_dir():
        raise ValueError("Choose a new MP4 output in an existing directory")
    return p

def validate_clip(spec):
    src=media(spec["file"]);info=probe(src)
    if not video_stream(info):raise ValueError("Video stream required")
    start=spec.get("in",0);end=spec.get("out",duration(info))
    if not finite(start,0,duration(info)) or not finite(end,0,duration(info)+.05) or end-start<.2:
        raise ValueError("Invalid trim range")
    speed=spec.get("speed",1);zoom=spec.get("zoom",1);zoom_end=spec.get("zoom_end",zoom)
    if not finite(speed,.5,2) or not finite(zoom,1,2) or not finite(zoom_end,1,2):
        raise ValueError("Speed .5..2, zoom 1..2")
    fade=spec.get("transition",0)
    if not finite(fade,0,2):raise ValueError("Transition seconds 0..2")
    return src,info,start,end,speed,zoom,float(fade)

def normalize_clip(spec,dest,w,h,fps):
    src,info,start,end,speed,zoom,fade=validate_clip(spec)
    length=(end-start)/speed
    cmd=ff_input(src)
    audio=any(s.get("codec_type")=="audio" for s in info["streams"])
    if not audio:cmd+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
    vf=f"[0:v]trim=start={start}:end={end},setpts=(PTS-STARTPTS)/{speed},fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    zoom_end=spec.get("zoom_end",zoom)
    if zoom_end!=zoom:
        # Continuous centered digital zoom: one output frame per normalized input frame.
        frames=max(1,round(length*fps)-1)
        vf+=f",scale={w*2}:{h*2}:flags=lanczos,zoompan=z='{zoom}+({zoom_end}-{zoom})*min(on/{frames},1)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={fps}"
    elif zoom>1:
        vf+=f",crop=trunc(iw/{zoom}/2)*2:trunc(ih/{zoom}/2)*2,scale={w}:{h}:flags=lanczos"
    vf+=",setsar=1,format=yuv420p[v]"
    if audio:af=f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS,atempo={speed},aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={length}[a]"
    else:af=f"[1:a]atrim=duration={length},asetpts=PTS-STARTPTS[a]"
    run("ffmpeg",cmd+["-filter_complex_threads","1","-filter_complex",vf+";"+af,"-map","[v]","-map","[a]",
        "-t",str(length),"-c:v","libx264","-preset","veryfast","-crf","20","-threads","2","-c:a","aac","-ar","48000",str(dest)],600)
    return duration(probe(dest)),fade

def montage(plan,destination):
    dest=output_path(destination);clips=plan.get("clips",[])
    if not isinstance(clips,list) or not 1<=len(clips)<=12:raise ValueError("Use 1..12 clips per montage")
    w,h=plan.get("width",1280),plan.get("height",720);fps=plan.get("fps",24)
    if (w,h) not in {(320,180),(640,360),(1280,720),(1920,1080),(1080,1920),(720,1280)} or fps not in {24,25,30,60}:
        raise ValueError("Unsupported output format")
    # Validate all before encoding; total timeline bounded.
    lengths=[(x[3]-x[2])/x[4] for x in map(validate_clip,clips)]
    if sum(lengths)>300:raise ValueError("Use segments of at most 5 minutes")
    with tempfile.TemporaryDirectory(prefix=".atlas-montage-",dir=dest.parent) as tmp:
        root=Path(tmp);segments=[];durations=[];transitions=[]
        for i,spec in enumerate(clips):
            p=root/f"clip{i}.mp4";length,fade=normalize_clip(spec,p,w,h,fps)
            segments.append(p);durations.append(length);transitions.append(fade)
        current=segments[0];total=durations[0]
        for i in range(1,len(segments)):
            nextseg=segments[i];fade=transitions[i];out=root/f"join{i}.mp4"
            if fade:
                if fade>=min(total,durations[i])-.05:raise ValueError("Dissolve exceeds clip duration")
                graph=f"[0:v]setpts=PTS-STARTPTS,fps={fps},settb=AVTB[v0];[1:v]setpts=PTS-STARTPTS,fps={fps},settb=AVTB[v1];[v0][v1]xfade=transition=fade:duration={fade}:offset={total-fade}[v];[0:a][1:a]acrossfade=d={fade}[a]"
            else:
                graph="[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]"
            run("ffmpeg",ff_input(current)+["-i",str(nextseg),"-filter_complex_threads","1","-filter_complex",graph,
                "-map","[v]","-map","[a]","-c:v","libx264","-preset","veryfast","-crf","20","-threads","2",
                "-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",str(out)],600)
            total=duration(probe(out));current=out
        report=probe(current)
        if not video_stream(report):raise RuntimeError("Invalid montage")
        os.link(current,dest)
    return {"output":str(dest),"duration":duration(report),"clips":len(clips),"video":video_stream(report)}

def composite(foreground,background,output):
    fg=media(foreground);dest=output_path(output);bg=Path(background).resolve()
    if not bg.is_file() or bg.suffix.lower() not in {".png",".jpg",".jpeg"}:
        raise ValueError("Choose a local background image")
    info=probe(fg);v=video_stream(info);length=duration(info)
    if not v or length>300:raise ValueError("Foreground video <=5 min required")
    w,h=v["width"],v["height"]
    if w%2 or h%2:raise ValueError("Even foreground dimensions required")
    graph=f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}[bg];[0:v]chromakey=0x00ff00:0.18:0.08[fg];[bg][fg]overlay=shortest=1[v]"
    with tempfile.TemporaryDirectory(prefix=".atlas-composite-",dir=dest.parent) as temp:
        out=Path(temp)/"composite.mp4"
        run("ffmpeg",ff_input(fg)+["-loop","1","-i",str(bg),"-t",str(length),"-filter_complex_threads","1",
            "-filter_complex",graph,"-map","[v]","-map","0:a:0?","-c:v","libx264","-preset","veryfast","-crf","20",
            "-pix_fmt","yuv420p","-threads","2","-c:a","aac",str(out)],600)
        report=probe(out)
        if not video_stream(report):raise RuntimeError("Invalid composite")
        os.link(out,dest)
    return {"output":str(dest),"duration":duration(report),"video":video_stream(report)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    a=s.add_parser("assemble");a.add_argument("plan");a.add_argument("output")
    b=s.add_parser("composite");b.add_argument("foreground");b.add_argument("background");b.add_argument("output")
    args=p.parse_args()
    result=montage(json.loads(Path(args.plan).read_text(encoding="utf-8")),args.output) if args.cmd=="assemble" else composite(args.foreground,args.background,args.output)
    print(json.dumps(result,ensure_ascii=False,indent=2))

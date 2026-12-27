"""Local trailer finishing and social exports. Python 3.10+, FFmpeg/FFprobe."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

FORMATS = {"film": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}
GRADES = {
    "neutral": [],
    "cinema": ["eq=contrast=1.07:saturation=0.94:gamma=1.02"],
    "fantasy": ["eq=contrast=1.04:saturation=1.12:gamma=1.02"],
    "dark": ["eq=contrast=1.10:saturation=0.90:gamma=0.96"],
}


def build_filters(profile, grade, framing="fit", preview=False,
                  denoise=False, sharpen=False, stabilize=False):
    w, h = FORMATS[profile]
    if preview:
        w, h = w // 3, h // 3
    out = []
    if stabilize:
        out.append("deshake")
    if denoise:
        out.append("hqdn3d=1.5:1.0:3:2")
    out.extend(GRADES[grade])
    if framing == "fit":
        out.extend([f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2",
                    f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"])
    elif framing == "fill":
        out.extend([f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2",
                    f"crop={w}:{h}"])
    else:
        raise ValueError("Unknown framing")
    if sharpen:
        out.append("unsharp=5:5:0.3:5:5:0")
    out.extend(["setsar=1", "format=yuv420p"])
    return ",".join(out), (w, h)


def render(source, destination, profile="film", grade="neutral", framing="fit",
           preview=False, denoise=False, sharpen=False, stabilize=False, normalize=False):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file() or source.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm", ".avi"}:
        raise ValueError("Choose an existing local video file")
    if destination.suffix.lower() != ".mp4" or destination.exists() or destination == source:
        raise ValueError("Choose a new MP4 output path")
    if not destination.parent.is_dir():
        raise ValueError("Output directory must exist")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg and FFprobe must be installed")
    filters, dimensions = build_filters(profile, grade, framing, preview, denoise, sharpen, stabilize)
    with tempfile.TemporaryDirectory(prefix=".atlas-render-", dir=destination.parent) as tmp:
        output = Path(tmp) / "render.mp4"
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin",
               "-protocol_whitelist", "file,pipe", "-i", str(source),
               "-map", "0:v:0", "-map", "0:a:0?", "-filter_threads", "1",
               "-vf", filters, "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "21", "-threads", "2", "-c:a", "aac", "-b:a", "160k"]
        if normalize:
            cmd += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"]
        cmd += ["-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart", str(output)]
        subprocess.run(cmd, check=True, timeout=3600)
        result = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0",
                                 "-show_entries", "stream=width,height,codec_name:format=duration",
                                 "-of", "json", str(output)], capture_output=True, text=True,
                                check=True, timeout=30)
        metadata = json.loads(result.stdout)
        stream = metadata["streams"][0]
        if (stream["width"], stream["height"]) != dimensions or float(metadata["format"]["duration"]) <= 0:
            raise RuntimeError("Output failed validation")
        # Atomic non-overwriting publication on filesystems with hard links (NTFS/ext4).
        os.link(output, destination)
    return {"path": str(destination), "profile": profile, "grade": grade, **metadata}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("destination")
    p.add_argument("--profile", choices=FORMATS, default="film")
    p.add_argument("--grade", choices=GRADES, default="neutral")
    p.add_argument("--framing", choices=["fit", "fill"], default="fit")
    for opt in ["preview", "denoise", "sharpen", "stabilize", "normalize"]:
        p.add_argument("--" + opt, action="store_true")
    args = vars(p.parse_args())
    try:
        print(json.dumps(render(**args), ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        p.exit(1, f"Render failed: {exc}\n")


if __name__ == "__main__":
    main()

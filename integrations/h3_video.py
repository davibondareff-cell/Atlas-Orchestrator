"""MiniMax H3 image-to-video for an Atlas Motion worker. No UI or launcher.

Use only with an explicit ZeroGPU opt-in. No ambient credentials, no retries,
no paid providers. See docs/h3-video.md for the desktop acceptance test.
"""
import io
import json
import math
from fractions import Fraction
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from PIL import Image, ImageOps

SPACE = "multimodalart/minimax-h3"
HOST = "https://multimodalart-minimax-h3.hf.space"
API = HOST + "/gradio_api/"
CANVAS = "960x544 · 16:9 fast"
FIELDS = ["prompt", "image_path", "last_image_path", "canvas",
          "duration", "steps", "seed", "upsample"]
MAX_BYTES = 64 * 1024 * 1024


class H3Error(RuntimeError):
    """Safe diagnostic, without remote text, paths or credentials."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise H3Error("redirect_blocked")


def _check_cancelled(cancelled, deadline):
    if cancelled():
        raise H3Error("cancelled")
    if time.monotonic() >= deadline:
        raise H3Error("timeout")


def _remote_error(value, status=None):
    text = str(value).lower()
    if status == 429 or any(x in text for x in ("quota", "gpu runs limit", "rate limit")):
        return H3Error("quota")
    if status in (401, 403):
        return H3Error("access_denied")
    if status in (404, 422):
        return H3Error("contract_changed")
    if status in (502, 503, 504):
        return H3Error("provider_unavailable")
    return H3Error("provider_error")


class _Session:
    def __init__(self, cancelled, timeout):
        self.cancelled = cancelled
        self.deadline = time.monotonic() + timeout
        self.client = build_opener(_NoRedirect)

    def check(self):
        _check_cancelled(self.cancelled, self.deadline)

    def request(self, route, data=None, mime="application/json"):
        self.check()
        headers = {"User-Agent": "AtlasMotion-H3/1"}
        if data is not None:
            headers["Content-Type"] = mime
        req = Request(API + route, data=data, headers=headers)
        try:
            return self.client.open(req, timeout=min(40, max(1, self.deadline - time.monotonic())))
        except HTTPError as exc:
            with exc:
                raise _remote_error(exc.read(4096), exc.code) from None
        except URLError as exc:
            code = "timeout" if isinstance(exc.reason, TimeoutError) else "provider_unavailable"
            raise H3Error(code) from None

    def json(self, *args):
        with self.request(*args) as response:
            data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise H3Error("bad_response")
        return json.loads(data)

    def check_contract(self):
        spec = self.json("info").get("named_endpoints", {}).get("/generate", {})
        params = spec.get("parameters", [])
        if ([p.get("parameter_name") for p in params] != FIELDS or
                CANVAS not in params[3].get("type", {}).get("enum", []) or
                not spec.get("returns") or spec["returns"][0].get("component") != "Video"):
            raise H3Error("contract_changed")

    def upload(self, payload, name):
        boundary = secrets.token_hex(18)
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="files"; '
                f'filename="{name}"\r\nContent-Type: image/png\r\n\r\n').encode()
        body += payload + f"\r\n--{boundary}--\r\n".encode()
        paths = self.json("upload", body, "multipart/form-data; boundary=" + boundary)
        if not (isinstance(paths, list) and len(paths) == 1 and
                isinstance(paths[0], str) and paths[0].startswith("/tmp/") and
                ".." not in paths[0]):
            raise H3Error("upload_failed")
        return {"path": paths[0], "orig_name": name, "meta": {"_type": "gradio.FileData"}}

    def run(self, args):
        job = self.json("call/v2/generate", json.dumps(args).encode())
        event_id = job.get("event_id", "")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", event_id):
            raise _remote_error(job)
        with self.request("call/generate/" + event_id) as response:
            event = ""
            while True:
                self.check()
                raw = response.readline(512_001)
                if not raw or len(raw) > 512_000:
                    raise H3Error("incomplete_stream")
                if raw.startswith(b"event:"):
                    event = raw[6:].strip().decode("ascii")
                if raw.startswith(b"data:"):
                    if event == "error":
                        raise _remote_error(raw)
                    if event == "complete":
                        values = json.loads(raw[5:])
                        if not isinstance(values, list) or not values:
                            raise H3Error("missing_output")
                        return _file_route(values[0])

    def download(self, route, target):
        with self.request(route) as response, target.open("xb") as output:
            while True:
                self.check()
                chunk = response.read(65536)
                if not chunk:
                    break
                if output.tell() + len(chunk) > MAX_BYTES:
                    raise H3Error("output_too_large")
                output.write(chunk)


def _file_route(value):
    if not isinstance(value, dict):
        raise H3Error("missing_output")
    f = value.get("video", value)
    if not isinstance(f, dict):
        raise H3Error("missing_output")
    # Never follow arbitrary URLs supplied by remote output; reconstruct on the fixed host.
    if f.get("url") and urlsplit(f["url"]).netloc not in ("", urlsplit(HOST).netloc):
        raise H3Error("unexpected_origin")
    path = f.get("path") or ""
    if not re.fullmatch(r"/tmp/[A-Za-z0-9._/-]+\.mp4", path) or ".." in path:
        raise H3Error("invalid_output_path")
    return "file=" + quote(path, safe="/")


def _frame(path):
    # Only send the selected picture, with generic filename and metadata removed.
    try:
        with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as src:
            if src.width * src.height > 16_777_216 or min(src.size) < 64:
                raise H3Error("invalid_image")
            img = ImageOps.exif_transpose(src).convert("RGB")
            if abs(img.width / img.height - 16/9) > 0.09:
                raise H3Error("landscape_16_9_required")
            img.thumbnail((1920, 1088), Image.Resampling.LANCZOS)
            img.info.clear()
            output = io.BytesIO()
            img.save(output, "PNG")
            return output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise H3Error("invalid_image") from None


def _verify(path, seconds, ffmpeg, ffprobe):
    if path.stat().st_size < 1024:
        raise H3Error("invalid_video")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    def execute(cmd):
        try:
            return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, check=True, timeout=30,
                                  creationflags=flags).stdout
        except (subprocess.SubprocessError, OSError):
            raise H3Error("decode_failed") from None
    input_args = ["-v", "error", "-protocol_whitelist", "file", "-f", "mov"]
    raw = execute([ffprobe, *input_args, "-show_entries",
                   "stream=codec_type,codec_name,width,height,avg_frame_rate,duration",
                   "-of", "json", str(path)])
    streams = json.loads(raw)["streams"]
    videos = [v for v in streams if v.get("codec_type") == "video"]
    if len(videos) != 1:
        raise H3Error("invalid_video")
    v = videos[0]
    if (v.get("width"), v.get("height")) != (960, 544):
        raise H3Error("wrong_resolution")
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    if len(audio) != 1:
        raise H3Error("missing_audio")
    if v.get("codec_name") != "h264" or audio[0].get("codec_name") != "aac":
        raise H3Error("unsupported_codec")
    try:
        fps = Fraction(v.get("avg_frame_rate", "0"))
    except (ZeroDivisionError, ValueError):
        raise H3Error("wrong_fps") from None
    if fps != 24:
        raise H3Error("wrong_fps")
    length = float(v.get("duration", 0))
    # This Space rounds up to 17*n+5 frames, so a request for 5s yields 124 frames.
    expected = math.ceil((seconds*24 - 5) / 17) * 17 + 5
    if not math.isfinite(length) or abs(length - expected/24) > 0.1:
        raise H3Error("wrong_duration")
    # Decode audio as bounded mono PCM. A stream header alone is not proof of audio.
    pcm = execute([ffmpeg, *input_args, "-xerror", "-i", str(path), "-map", "0:a:0",
                   "-ac", "1", "-ar", "8000", "-t", "6", "-f", "s16le", "pipe:1"])
    if abs(len(pcm)/16000 - length) > 0.2:
        raise H3Error("invalid_audio_length")
    samples = execute([ffmpeg, *input_args, "-xerror", "-i", str(path), "-map", "0:v:0",
                       "-vf", "scale=48:27", "-pix_fmt", "gray", "-fps_mode", "passthrough",
                       "-frames:v", str(expected + 2), "-f", "rawvideo", "pipe:1"])
    stride = 48 * 27
    if abs(len(samples) - expected*stride) > stride:
        raise H3Error("wrong_frame_count")
    if len({samples[i:i+stride] for i in range(0, len(samples), stride)}) < 3:
        raise H3Error("static_output")
    return {"seconds": length, "frames": len(samples)//stride, "width": 960,
            "height": 544, "fps": 24, "audio": True, "review": "pending"}


def preflight():
    """Reachability and input contract only. No asset, credential or GPU call."""
    try:
        _Session(lambda: False, 20).check_contract()
    except (OSError, HTTPException):
        raise H3Error("provider_unavailable") from None
    except (ValueError, TypeError, AttributeError, IndexError):
        raise H3Error("bad_response") from None
    return {"space": SPACE, "schema": "compatible", "generation_verified": False}


def generate(first, prompt, output, *, allow_remote=False, last=None,
             seconds=5, steps=16, seed=42,
             cancelled=lambda: False, progress=lambda stage: None, timeout=300,
             ffmpeg="ffmpeg", ffprobe="ffprobe"):
    """One explicit worker request. Anonymous Space only."""
    if allow_remote is not True:
        raise H3Error("cloud_disabled")
    if (not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 6000 or
            type(seconds) is not int or seconds not in (3, 4, 5) or
            type(steps) is not int or not 10 <= steps <= 28 or
            type(seed) is not int or not 0 <= seed < 2**31 or
            type(timeout) is not int or not 1 <= timeout <= 600):
        raise H3Error("invalid_request")
    if not all(shutil.which(p) for p in (ffmpeg, ffprobe)):
        raise H3Error("missing_ffmpeg")
    target = Path(output).absolute()
    if target.suffix.lower() != ".mp4" or target.exists() or target.is_symlink():
        raise H3Error("new_mp4_path_required")
    session = _Session(cancelled, timeout)
    try:
        session.check()
        start = _frame(first)
        end = _frame(last) if last is not None else None
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent, prefix=".h3-") as tmp:
            progress("checking")
            session.check_contract()
            progress("uploading")
            args = dict(prompt=prompt.strip(), image_path=session.upload(start, "start.png"),
                        last_image_path=session.upload(end, "end.png") if end else None,
                        canvas=CANVAS, duration=seconds, steps=steps, seed=seed, upsample=False)
            progress("generating")
            route = session.run(args)
            progress("downloading")
            part = Path(tmp) / "clip.mp4"
            session.download(route, part)
            session.check()
            progress("validating")
            report = _verify(part, seconds, ffmpeg, ffprobe)
            session.check()
            # Atomic, no overwrite, including concurrent jobs with the same name.
            try:
                target.hardlink_to(part)
            except FileExistsError:
                raise H3Error("new_mp4_path_required") from None
            except OSError:
                raise H3Error("output_filesystem_error") from None
            return dict(report, file=str(target), engine=SPACE, seed=seed, steps=steps)
    except TimeoutError:
        raise H3Error("timeout") from None
    except (KeyError, ValueError, TypeError, AttributeError, IndexError):
        raise H3Error("bad_response") from None
    except (OSError, HTTPException):
        raise H3Error("io_error") from None


ENGINE_ID = "hf_minimax_h3"
_STAGES = {
    "checking": (0.05, "Comprobando MiniMax H3"),
    "uploading": (0.10, "Enviando los fotogramas elegidos"),
    "generating": (0.20, "Esperando el video de MiniMax H3"),
    "downloading": (0.85, "Descargando el MP4"),
    "validating": (0.93, "Verificando video y audio"),
}


def render_scene(first, prompt, exports_dir, *, preset, allow_cloud_free=False,
                 remote_confirmed=False, last=None, seconds=5, steps=16, seed=42,
                 progress_cb=None, cancelled=lambda: False,
                 ffmpeg="ffmpeg", ffprobe="ffprobe"):
    """Return the desktop worker result for a single approved 16:9 scene.

    Only the trusted backend resolves project images, export directory and
    binaries. Never forward arbitrary arguments or client paths.
    """
    if allow_cloud_free is not True or remote_confirmed is not True:
        raise H3Error("cloud_disabled")

    def stage(name):
        if progress_cb is not None:
            progress_cb(*_STAGES[name])

    out = Path(exports_dir) / ("h3_" + secrets.token_hex(10) + ".mp4")
    meta = generate(first, prompt, out, allow_remote=True, last=last, seconds=seconds,
                    steps=steps, seed=seed, cancelled=cancelled, progress=stage,
                    ffmpeg=ffmpeg, ffprobe=ffprobe)
    exported = meta.pop("file")
    return dict(export_path=exported, export_filename=out.name, preset=preset,
                render_engine_requested=ENGINE_ID, visual_engine_used=ENGINE_ID,
                visual_engine_ids=[ENGINE_ID], shots_count=1, media_probe=meta,
                fallback_notices=[], subtitles={"enabled": False},
                audio={"effects": True, "source": "generated"},
                semantic_video_verified=False, review="pending")

"""Offline worker tests. Only the HTTP responses are simulated."""
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, PngImagePlugin

import h3_video as h


class FakeSpace:
    def __init__(self):
        self.requests = []
        self.clip = b""
        self.schema = {
            "named_endpoints": {"/generate": {
                "parameters": [{"parameter_name": key, "type": {"enum": ["960x544 · 16:9 fast"]}}
                               for key in ("prompt","image_path","last_image_path","canvas",
                                           "duration","steps","seed","upsample")],
                "returns": [{"component": "Video"}]}}}
        self.events = (b"event: heartbeat\ndata: null\n\nevent: complete\n"
                       b'data: [{"video":{"path":"/tmp/gradio/key/movie.mp4"}},"unused"]\n\n')

    def open(self, req, timeout):
        self.requests.append(req)
        assert req.full_url.startswith("https://multimodalart-minimax-h3.hf.space/gradio_api/")
        route = req.full_url[len(h.API):]
        if route == "info":
            return io.BytesIO(json.dumps(self.schema).encode())
        if route == "upload":
            assert req.data.startswith(b"--") and b"image/png" in req.data
            return io.BytesIO(b'["/tmp/gradio/abcd/input.png"]')
        if route == "call/v2/generate":
            return io.BytesIO(b'{"event_id":"test-id"}')
        if route == "call/generate/test-id":
            return io.BytesIO(self.events)
        if route == "file=/tmp/gradio/key/movie.mp4":
            return io.BytesIO(self.clip)
        raise AssertionError(route)


class H3Tests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.start = self.folder / "private-title.png"
        meta = PngImagePlugin.PngInfo()
        meta.add_text("name", "SECRET_METADATA")
        Image.new("RGB", (256, 144), "green").save(self.start, pnginfo=meta)
        self.output = self.folder / "result.mp4"
        self.fake = FakeSpace()
        p = patch.object(h, "build_opener", return_value=self.fake)
        p.start()
        self.addCleanup(p.stop)

    def make_clip(self, still=False):
        clip = self.folder / "fixture.mp4"
        video = "color=red:s=960x544:r=24" if still else "testsrc2=s=960x544:r=24"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", video,
                        "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", str(124/24), "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", str(clip)], check=True)
        self.fake.clip = clip.read_bytes()

    def run_case(self, **opts):
        opts.setdefault("allow_remote", True)
        return h.generate(self.start, "test", self.output, **opts)

    def failure(self, code, **opts):
        with self.assertRaises(h.H3Error) as cm:
            self.run_case(**opts)
        self.assertEqual(cm.exception.code, code)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.folder.glob(".h3-*")))

    def test_disabled_by_default(self):
        with self.assertRaisesRegex(h.H3Error, "cloud_disabled"):
            h.generate(self.start, "test", self.output)
        self.assertEqual(self.fake.requests, [])

    def test_no_token_interface(self):
        with self.assertRaises(TypeError):
            self.run_case(token="test")
        self.assertEqual(self.fake.requests, [])

    def test_app_requires_cloud_and_explicit_approval(self):
        for cloud, approved in ((False, True), (True, False), (True, "true")):
            with self.assertRaisesRegex(h.H3Error, "cloud_disabled"):
                h.render_scene(self.start, "test", self.folder, preset="test",
                               allow_cloud_free=cloud, remote_confirmed=approved)
        self.assertEqual(self.fake.requests, [])

    def test_app_export(self):
        self.make_clip()
        stages = []
        result = h.render_scene(self.start, "test", self.folder, preset="test",
                                allow_cloud_free=True, remote_confirmed=True,
                                progress_cb=lambda value, msg: stages.append((value, msg)))
        out = self.folder / result["export_filename"]
        self.assertEqual(result["export_path"], str(out))
        self.assertEqual(out.read_bytes(), self.fake.clip)
        self.assertEqual(result["visual_engine_used"], "hf_minimax_h3")
        self.assertEqual(result["media_probe"]["fps"], 24)
        self.assertEqual(result["review"], "pending")
        self.assertFalse(result["semantic_video_verified"])
        self.assertEqual([x[0] for x in stages], [0.05, 0.10, 0.20, 0.85, 0.93])

    def test_app_failure_no_fallback(self):
        self.fake.events = b'event: error\ndata: "quota exceeded"\n'
        with self.assertRaisesRegex(h.H3Error, "quota"):
            h.render_scene(self.start, "test", self.folder, preset="test",
                           allow_cloud_free=True, remote_confirmed=True)
        self.assertFalse(list(self.folder.glob("h3_*")))

    def test_invalid_duration_and_steps(self):
        self.failure("invalid_request", seconds=10)
        self.failure("invalid_request", steps=0)
        self.assertEqual(self.fake.requests, [])

    def test_portrait_rejected_before_upload(self):
        Image.new("RGB", (144, 256)).save(self.start)
        self.failure("landscape_16_9_required")
        self.assertEqual(self.fake.requests, [])

    def test_invalid_last_before_upload(self):
        self.failure("invalid_image", last=self.folder / "missing")
        self.assertEqual(self.fake.requests, [])

    def test_no_spend_if_schema_changed(self):
        self.fake.schema["named_endpoints"]["/generate"]["parameters"].pop()
        self.failure("contract_changed")
        self.assertEqual(len(self.fake.requests), 1)

    def test_cancel_before_submit(self):
        self.failure("cancelled", cancelled=lambda: len(self.fake.requests) == 2)
        self.assertEqual(len(self.fake.requests), 2)

    def test_remote_quota_no_retry_no_ambient_tokens(self):
        self.fake.events = b'event: error\ndata: "ZeroGPU quota exceeded"\n'
        with patch.dict(os.environ, {"HF_TOKEN": "unused"}):
            self.failure("quota")
        self.assertEqual(len(self.fake.requests), 4)
        for req in self.fake.requests:
            self.assertFalse(req.has_header("X-hf-authorization"))

    def test_unsafe_result(self):
        self.fake.events = (b'event: complete\ndata: [{"path":"/tmp/gradio/x.mp4",'
                            b'"url":"https://example.org/invalid.mp4"}]\n')
        self.failure("unexpected_origin")
        self.assertEqual(len(self.fake.requests), 4)

    def test_empty_result(self):
        self.failure("invalid_video")

    def test_non_video(self):
        self.fake.clip = b"not an mp4" * 1024
        self.failure("decode_failed")

    def test_cut_stream(self):
        self.fake.events = b"event: heartbeat\ndata: null\n"
        self.failure("incomplete_stream")

    def test_preserve_existing_target(self):
        self.output.write_bytes(b"original")
        with self.assertRaisesRegex(h.H3Error, "new_mp4_path_required"):
            self.run_case()
        self.assertEqual(self.output.read_bytes(), b"original")
        self.assertEqual(self.fake.requests, [])

    def test_static_encode(self):
        self.make_clip(still=True)
        self.failure("static_output")

    def test_video_and_metadata(self):
        self.make_clip()
        stages = []
        result = self.run_case(last=self.start, progress=stages.append)
        self.assertEqual(result["review"], "pending")
        self.assertEqual(result["frames"], 124)
        self.assertEqual(self.output.read_bytes(), self.fake.clip)
        self.assertEqual(stages, ["checking","uploading","generating","downloading","validating"])
        for upload in self.fake.requests[1:3]:
            self.assertNotIn(b"SECRET_METADATA", upload.data)
            self.assertNotIn(b"private-title", upload.data)
        payload = json.loads(self.fake.requests[3].data)
        self.assertEqual(payload["last_image_path"]["orig_name"], "end.png")
        self.assertFalse(payload["upsample"])
        self.assertEqual(payload["steps"], 16)
        self.assertEqual(payload["seed"], 42)
        self.assertEqual(payload["duration"], 5)
        self.assertFalse(list(self.folder.glob(".h3-*")))


if __name__ == "__main__":
    unittest.main()

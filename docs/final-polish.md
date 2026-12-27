# Atlas Motion — Final Polish

A panel within the existing editor, available for generated clips, imported footage, game trailers, original anime and short films. Preserve originals; offer preview, undo through separate outputs and review intervals. Do not automatically delete artistic black frames, still shots, silence or cuts.

## Implemented offline adapter

Python + installed FFmpeg/FFprobe:
```powershell
py integrations/polish.py inspect input.mp4
py integrations/polish.py compare original.mp4 encoded.mp4
py integrations/polish.py finish input.mp4 finished.mp4 --deband --deflicker --normalize
py integrations/polish.py finish input.mp4 upscale.mp4 --height 1080
py integrations/polish.py finish input.mp4 smooth.mp4 --fps 30
py -m unittest discover -s integrations -p test_polish.py
```

Inspection reports black/frozen intervals, silence, measured loudness (if audio exists), stream metadata and inspected window. Treat intervals as review prompts, not errors. Default scan is up to 120s; for long productions scan segments separately and preserve offsets. Compare only aligned encodes of identical content/resolution/FPS/duration using SSIM and PSNR. These are distortion metrics, not story, identity or artistic quality scores.

Finishing options are independently selectable. Debanding and deflicker may hide detail or intentional light pulses; motion interpolation may introduce artifacts and requires higher processing time. Offer opt-in per shot and A/B preview. Conventional Lanczos scaling is not neural recovery. The renderer supports SDR; HDR requires a dedicated color-managed workflow. After export, inspect and verify the output. Never overwrite source. Integrate with existing cinema renderer, OTIO timeline and reference cards. Use explicit per-shot regeneration via the existing model adapter, not a general automatic promise.

## New candidate tools (audit before installing)
| Tool | Purpose | Upstream |
|---|---|---|
| FFmpeg Quality Metrics | Reference comparison using SSIM/PSNR/VMAF when backend supports it | https://github.com/slhck/ffmpeg-quality-metrics |
| VMAF | Perceptual encode comparison | https://github.com/Netflix/vmaf |
| Real-ESRGAN NCNN Vulkan | Portable alternative to heavy PyTorch restoration | https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan |
| RIFE NCNN Vulkan | Portable alternative for frame interpolation | https://github.com/nihui/rife-ncnn-vulkan |
| waifu2x NCNN Vulkan | Candidate anime frame cleanup/upscale | https://github.com/nihui/waifu2x-ncnn-vulkan |
| QCTools | Additional visual QC workstation candidate | https://github.com/bavc/qctools |
| libplacebo | GPU processing/color candidate; evaluate existing FFmpeg build first | https://github.com/haasn/libplacebo |
| BasicSR | Restoration research candidate, remote/heavy until proven feasible | https://github.com/XPixelGroup/BasicSR |
| OpenImageIO | Image metadata, conversions and EXR workflow candidate | https://github.com/AcademySoftwareFoundation/OpenImageIO |

Check upstream release integrity and licenses (including model weights and commercial distribution), actual available disk/RAM, and GPU Vulkan driver support. Test portable variants on a small synthetic or authorized image/frame pair first; do not assume integrated Vega or an older GPU is compatible. Limit processing to one job. If unsupported, keep the local FFmpeg path and defer model weights. Do not duplicate the existing Real-ESRGAN/RIFE registry entries merely because a different runtime becomes available; record the runtime variant under the appropriate capability.

Reuse existing verified FFmpeg, OpenCV, OpenColorIO, MediaInfo, PySceneDetect, OpenTimelineIO, Pedalboard, PyLoudNorm, SoundFile, librosa and PySubs2. New tools count only after installation and smoke test. Prioritize ffmpeg-quality-metrics and available built-in filters on the resource-limited Windows system; do not build heavy C++ toolchains by default.

## UI and quality policy
- Before/after preview per shot, issue markers and timestamps, simple preset (preview/professional/cinema) with advanced controls.
- Show measured input/output size, frame rate, duration, audio loudness and review flags; do not invent a universal AI quality percentage.
- Keep intentional cuts, character identity and effects, preserve natural camera motion. Use available semantic reference analysis for high-level checks once integrated; user corrections remain local.
- Allow selected clip regeneration through genuine provider adapter only when authorized and within budget.
- Respect actual supported resolution and frame rate; 4K output resolution is not proof of 4K detail.

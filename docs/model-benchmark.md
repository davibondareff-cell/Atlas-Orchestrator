# Atlas Motion — comparison with frontier video generation workflows

## Public technical foundations
- OpenAI's original Sora research report describes video and image compression into latent spacetime patches and a text-conditioned diffusion transformer. The report does not disclose full implementation or training details: https://openai.com/index/video-generation-models-as-world-simulators/
- Meta Movie Gen research describes a family of media models, including a large transformer for video and synchronized audio: https://ai.meta.com/research/publications/movie-gen-a-cast-of-media-foundation-models
- Wan 2.2 documents separate denoising experts for coarse layout and later detail in its A14B models: https://github.com/Wan-Video/Wan2.2
- LTX-2 documents parallel audio/video token streams with cross-attention: https://github.com/Lightricks/LTX-2
- Runway publicly describes reference-conditioned character, object and environment consistency: https://runwayml.com/research/introducing-runway-gen-4

These are documented examples, not a claim that every current model uses the same architecture or that proprietary internals are known. Atlas Motion will orchestrate inference, references, scene planning, per-shot controls and finishing; it will not claim to have trained a foundation video model. Prefer legitimately available open models and free compute; validate model license and actual provider quota. Never automatically route to a paid provider.

## Test protocol
Use model-benchmark.json (six original cases). Keep prompt, reference image and settings aligned. Record actual model version, resolution, duration, FPS, compute / elapsed time, seed if supported, known cost and status. Use the same authorized original reference asset per comparison case. If a model cannot use a given image or settings, record the mismatch or unavailable status instead of forcing results. Do not fetch protected music or recreate third-party assets. Test clips are silent by default.

For each eligible engine, run a small first attempt, then two further attempts when free quota permits. Compare blinded clips with the same rubric by reviewer: adherence to prompt, identity preservation, temporal continuity, motion/physics, camera intent and visual fidelity (1-5 each). Automated Final Polish inspection reports duration, stream metadata and review intervals separately; silence and intentional cuts/freeze are not automatic quality failures. Do not use SSIM/PSNR as a ranking of different generated content. Retain original files locally and don't publish references, private media or provider credentials in public GitHub.

## CLI
Prepare a local record JSON array; examples:
```json
[
  {"case":"physics","engine":"Wan","status":"unavailable","reason":"No authorized free compute"},
  {"case":"physics","engine":"Local procedure","status":"rendered","file":"local.mp4","model_version":"local","attempt":1}
]
```
Run:
```powershell
py integrations/model_benchmark.py docs/model-benchmark.json local-results.json
py -m unittest discover -s integrations -p test_model_benchmark.py
```
No provider requests or uploads are made by this script. A procedural render is a useful control but is not a frontier generative model result. Actual cross-model results are pending authorized access.

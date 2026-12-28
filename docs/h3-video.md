# MiniMax H3 in the existing Atlas Motion editor

AM-H3-001 supplies the worker. AM-H3-002 owns the native integration and release test.
There is no extra executable. The worker depends on an external community Space,
its availability and its anonymous GPU allowance. It does not call Flow, use any
tokens, retry a job, or switch engines.

## Windows wiring for AM-H3-002

1. Inspect the current desktop source and the existing export result schema.
   Put the reviewed `integrations/h3_video.py` in the desktop engines package.
   Use the app's Python 3.10+ environment, Pillow with Image.Resampling,
   and its trusted FFmpeg and ffprobe binaries. No model weights or GPU on the PC.
   Include the engine in the current build. Use an export directory on a
   filesystem with hard links, normally NTFS. Preserve the last working build.
2. Add the explicit ID `hf_minimax_h3` in the existing engine selector
   (`atlas_motion/ui/index.html`), render request (`ui/static/app.js`,
   `triggerRender`) and `RENDER_ENGINE_CHOICES` in `engines/video_engine.py`.
   Label it “MiniMax H3 · en línea · cuota gratuita”. Keep it out of Auto.
   Reject unsupported requests before any generic engine or local fallback.
3. Support one landscape scene with an initial frame and optional final frame.
   Show the two selected previews, motion prompt, actual 960×544 canvas, 24 fps,
   requested 3/4/5 seconds, steps 10–28 and seed. The server rounds duration
   to a supported frame count. Do not promise an exact duration or 720p.
   Reject missing input, other aspects, multiple shots or silently ignored effects.
4. Use the existing cloud setting and a separate unchecked confirmation for this
   job. Explain “Se enviarán el texto y las imágenes seleccionadas al Space
   público de MiniMax H3 en Hugging Face.” Clear approval on edits or a new job.
   Bind consent to the submitted scene. Never auto-send a project on open.
   Resolve asset IDs within that project on the backend. Do not pass user paths,
   executable names, credentials, URLs or arbitrary keyword arguments from the UI.
5. Call the following from the background render worker, before auto-selection.
   Names in this example denote values mapped from the current app. Adapt them
   to the real project schema. Preserve the user's motion prompt verbatim.

```python
from . import h3_video

if requested_engine == h3_video.ENGINE_ID:
    if aspect != "16:9" or len(scenes) != 1 or not first_frame:
        raise h3_video.H3Error("single_landscape_scene_required")
    return h3_video.render_scene(
        first_frame, motion_prompt, EXPORTS_DIR,
        preset=export_preset,
        allow_cloud_free=allow_cloud_free,
        remote_confirmed=approved_for_this_job,
        last=last_frame_or_none, seconds=duration_s, steps=steps, seed=seed,
        progress_cb=progress_cb, cancelled=cancel_event.is_set,
        ffmpeg=trusted_ffmpeg, ffprobe=trusted_ffprobe,
    )
```

6. On success attach the real file to preview and export. Keep the native audio.
   The progress fractions represent stages, not a prediction of completion.
   Show “Video generado · revisión visual pendiente”. Check the existing
   player and media probe expectations against the worker's return dictionary.
   Do not change the requested ID, mark motion verified, or auto-publish.
7. Catch `H3Error` at the job boundary. Use safe error codes, never raw remote
   messages. Preserve the project, keep manual retry available, and leave
   the previous export intact. Cancellation stops local processing between
   operations. A job already accepted by the provider may still run.

| Error | Spanish UI |
| --- | --- |
| cloud_disabled | Activá la nube gratuita y confirmá este envío. |
| quota | Se agotó la cuota gratuita de H3. Podés volver a intentarlo más tarde. |
| access_denied | El servidor no permite el acceso anónimo. |
| timeout, provider_unavailable, incomplete_stream | H3 no respondió o interrumpió el envío. Probá más tarde. |
| contract_changed | La API cambió. Hay que actualizar el conector. |
| invalid_image, landscape_16_9_required | Elegí imágenes horizontales 16:9 en PNG, JPEG o WebP. |
| static_output | El video parece fijo. Revisá la toma. |
| missing_ffmpeg, output_filesystem_error | Revisá FFmpeg, ffprobe y los permisos de la carpeta de exportación en NTFS. |
| cancelled | Se canceló la espera local. |
| other | No se pudo generar o validar el MP4. Mostrar solo el código de error. |

## Verification

Run `py -m unittest discover -s integrations -p test_h3_video.py -v` from
the shared repository. The tests substitute HTTP responses and use real
FFmpeg and ffprobe. Tests use libx264 and AAC. No network or assets are needed.
`preflight()` checks only the live endpoint contract, never GPU availability.

Separate live checks on Linux used anonymous access and neutral synthetic
geometry. Both jobs requested 3 s, 10 steps and seed 42. Each decoded as
73 frames of H.264 at 960×544, 24 fps, with AAC audio. A first-frame-only
render rolled a block right instead of sliding it. With a final frame added
through `render_scene`, it reached the target pose but still rolled.
A subsequent free request for a different control returned `quota`.
The output checks include frame variation at low resolution. Noise and camera
motion can pass that test. No narrative, anatomy or character fidelity is implied.

### Required desktop evidence

- With cloud off, missing consent, invalid images, a simulated quota error and
  cancellation, verify no silent fallback, charge, duplicate job or false success.
- In the rebuilt original Atlas Motion on Windows, click **Generar** using a
  neutral synthetic test image and explicit opt-in. Record verified engine,
  real duration, dimensions, fps, audio, and playback in editor and exported MP4.
  Keep evidence private except for aggregate results. A live quota block leaves
  this step blocked. A mock, schema response or old file cannot satisfy it.
- For creative review, use only approved material. Review start, middle and
  end for identity, hand contact, effect origins, direction and camera travel.
  Use a separate human decision for quality. Never publish private footage.

Before distributing a commercial build, review current provider terms and
the [model license](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE)
for the intended deployment. Anonymous demo access does not ensure production
capacity. [Space](https://huggingface.co/spaces/multimodalart/minimax-h3) ·
[Space implementation](https://huggingface.co/spaces/multimodalart/minimax-h3/blob/main/app.py) ·
[Spaces API](https://huggingface.co/docs/hub/spaces-api-endpoints).

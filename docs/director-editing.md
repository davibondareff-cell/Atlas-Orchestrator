# Atlas Motion — Director and Montage

## Continuity
The Director module checks structured narrative plans before spending compute on generation. Each shot declares scene, narrative purpose, action, camera, screen direction, original-character references, starting and ending states (location, costume, prop, condition, pose, appearance), and causes of visual changes. Carry states across shots and flag unexplained changes. A bridge field can explicitly establish a time jump, new location or camera axis. The report is a set of review issues and ordered, dependency-aware generation prompts. It is not proof that generated video matches those states; semantic observation and user review still need to be integrated.

## Tested local operations
```powershell
py integrations/director.py my-storyboard.json
py integrations/montage.py assemble my-timeline.json montage.mp4
blender -b --factory-startup -t 2 -P integrations/blender_background.py -- --output background.png --width 640 --height 360 --angle low --samples 48
py integrations/montage.py composite foreground-green.mp4 background.png composition.mp4
py -m unittest discover -s integrations -p test_director_montage.py
```
Example structure for my-timeline.json:
```json
{"width":1280,"height":720,"fps":24,"clips":[
 {"file":"local-shot-a.mp4","in":0.1,"out":3,"speed":0.5,"zoom":1.0,"zoom_end":1.2},
 {"file":"local-shot-b.mp4","out":2.5,"transition":0.3}
]}
```
Transition is seconds of dissolve from the previous segment; 0 is a hard cut. Speed 0.5 is slowed by half, 2 is accelerated. Digital zoom does not create a new 3D viewpoint. Use original Blender/Godot geometry for actual perspectives. Montage reads local input only, preserves sources, normalizes clips to a common size/rate, preserves and time-stretches available audio, uses silence for clips with no audio, and exports MP4. Limit prototype batches to twelve shots/five minutes; repeated transitions can re-encode, so optimize to a single timeline renderer for longer projects. Chroma key currently expects a green background and accepts a local still plate; complex rotoscoping/moving plates require further integration. The Blender script is a fresh headless original stylized geometric set with three camera viewpoints, not a finished AAA scene.

## Integration
Reuse OpenTimelineIO, FFmpeg, PyAV, MoviePy, OpenCV, PySceneDetect, Blender and Godot. Evaluate libopenshot (timeline and effects), MLT (montage), Natron/OpenFX (compositing) and other candidates listed in phase-tool-catalog.json. Do not duplicate the installed tool count or blindly install. Connect structured continuity to actual shot-generation decisions and review generated output for identity and spatial/temporal coherence. Use Final Polish QA and regenerate only selected shots; flag intentional transitions and preserve artistic edits. Keep clips, user projects and reference assets private.

## 100 verified tools milestone
Use phase-tool-catalog.json as a candidate backlog for this phase. Audit official upstream, version, licenses and weights, platform, resources and independent actual workflow contribution. Install the light/installed-reuse candidates first; do not install heavy GPU workloads without checking available storage, GPU and RAM. Count only genuinely integrated and smoke-tested independent tools. Group runtime variants under one tool, and do not count dependencies alone. Report every blocked tool and keep selecting alternatives. The catalog is not an installation receipt. Validate the complete montage/continuity workflow on Windows.

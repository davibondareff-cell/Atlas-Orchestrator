"""Structured continuity checks and original shot-by-shot generation briefs."""
import argparse
import json
import math
from pathlib import Path

AXIS={"left-to-right","right-to-left","neutral"}
STATE_FIELDS={"location","costume","prop","condition","pose","appearance"}


def review(plan):
    shots=plan.get("shots")
    if not isinstance(shots,list) or not shots:
        raise ValueError("A plan requires at least one shot")
    known=plan.get("characters",{})
    if not isinstance(known,dict):
        raise ValueError("characters must be a map of original character references")
    issues=[];compiled=[];prior={};ids=set();last_axis=None;last_scene=None;pos=0
    def issue(shot,code,detail,severity="review"):
        issues.append({"shot":shot,"code":code,"detail":detail,"severity":severity})
    for s in shots:
        sid=s.get("id")
        if not isinstance(sid,str) or not sid or sid in ids:
            raise ValueError("Shot IDs must be unique")
        ids.add(sid)
        seconds=s.get("seconds")
        if not isinstance(seconds,(float,int)) or isinstance(seconds,bool) or not math.isfinite(seconds) or not 0<seconds<=120:
            raise ValueError(f"Invalid target duration: {sid}")
        scene=s.get("scene","");action=s.get("action","");purpose=s.get("purpose","")
        camera=s.get("camera","");bridge=s.get("bridge","")
        if not all(isinstance(x,str) for x in (scene,action,purpose,camera,bridge)):
            raise ValueError(f"Invalid shot text: {sid}")
        if not all(x.strip() for x in (scene,action,purpose,camera)):
            issue(sid,"missing_direction","Scene, narrative purpose, action or camera is missing.","error")
        if last_scene and scene!=last_scene and not bridge.strip():
            issue(sid,"scene_jump","Scene changed without explicit transition or explanation.")
        axis=s.get("axis","neutral")
        if axis not in AXIS:
            raise ValueError("Invalid screen direction")
        if last_axis and axis!="neutral" and last_axis!="neutral" and axis!=last_axis and not bridge.strip():
            issue(sid,"axis_reverse","Screen direction reversed; establish new axis or explain.")
        if scene!=last_scene or axis=="neutral":
            last_axis=None if axis=="neutral" else axis
        else:
            last_axis=axis
        last_scene=scene
        before=s.get("before",{});after=s.get("after",{})
        if not isinstance(before,dict) or not isinstance(after,dict):
            raise ValueError("State maps required")
        if set(before)!=set(after):
            issue(sid,"state_coverage","Every visible character needs a before and after state.","error")
        changes=s.get("change_reason",{})
        if not isinstance(changes,dict): raise ValueError("change_reason must be a map")
        for name in sorted(set(before)|set(after)):
            if name not in known:
                issue(sid,"unknown_character",name,"error")
            start=before.get(name,{});end=after.get(name,{})
            if not isinstance(start,dict) or not isinstance(end,dict):
                raise ValueError("Character state must be an object")
            for state in (start,end):
                if any(k not in STATE_FIELDS or not isinstance(v,str) for k,v in state.items()):
                    raise ValueError("Unsupported state field or type")
            if name in prior:
                old=prior[name]
                for key,value in old.items():
                    if key not in start:
                        issue(sid,"missing_state",f"{name}: {key} omitted from next shot.")
                    elif start[key]!=value and not bridge.strip():
                        issue(sid,"continuity_jump",f"{name}: {key} changed from {value} to {start[key]} without a bridge.")
            if start!=end and not str(changes.get(name,"")).strip():
                issue(sid,"unexplained_change",f"{name}: state changes during shot without a declared cause.")
            prior[name]=dict(end)
        refs={n:known[n] for n in before if n in known}
        prompt=f"Narrative purpose: {purpose}. Scene: {scene}. Action: {action}. Camera: {camera}. Screen direction: {axis}. "
        prompt+=f"Original character references: {json.dumps(refs,ensure_ascii=False)}. Initial state: {json.dumps(before,ensure_ascii=False)}. "
        prompt+=f"End state: {json.dumps(after,ensure_ascii=False)}. Causes of change: {json.dumps(changes,ensure_ascii=False)}. "
        if bridge:prompt+=f"Intentional transition: {bridge}. "
        prompt+=f"Target duration {seconds} seconds; keep all unchanged costume, props and spatial continuity. Do not invent missing actions."
        compiled.append({"id":sid,"start":pos,"seconds":seconds,"depends_on":[compiled[-1]["id"]] if compiled else [],"prompt":prompt})
        pos=round(pos+seconds,3)
    return {"schema":"atlas-motion/director@1","target_duration":pos,"issues":issues,"shots":compiled,
            "ready_for_review":not issues,"note":"Checks declared shot states and intent; does not prove visual or narrative coherence in rendered footage."}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");a=p.parse_args()
    print(json.dumps(review(json.loads(Path(a.plan).read_text(encoding="utf-8"))),ensure_ascii=False,indent=2))

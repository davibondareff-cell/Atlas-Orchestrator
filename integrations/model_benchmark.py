"""Measure actual locally provided benchmark outputs; do not invoke services."""
import argparse
import json
import math
from pathlib import Path
from polish import inspect

SCHEMA="atlas-motion/benchmark@1"
STATUSES={"rendered","unavailable","not_run","blocked"}


def summarize(suite, records, inspect_media=True):
    if suite.get("schema")!=SCHEMA or not isinstance(records,list):
        raise ValueError("Invalid benchmark input")
    cases={c["id"]:c for c in suite["cases"]}
    criteria=set(suite["criteria"])
    rows=[];seen=set()
    for r in records:
        key=(r.get("case"),r.get("engine"),r.get("attempt",1))
        if key in seen or key[0] not in cases or not isinstance(key[1],str) or not key[1].strip():
            raise ValueError("Invalid or duplicate test record")
        seen.add(key);status=r.get("status")
        if status not in STATUSES:raise ValueError("Invalid status")
        row={"case":key[0],"engine":key[1],"attempt":key[2],"status":status}
        for prop in ("model_version","reference_id","seed","elapsed_seconds","cost","reason"):
            if prop in r:row[prop]=r[prop]
        if status=="rendered":
            if cases[key[0]].get("needs_reference") and not r.get("reference_id"):
                raise ValueError("Reference-assisted cases must record the shared reference identifier")
            if not r.get("file"):raise ValueError("Rendered record needs an actual local media file")
            if inspect_media:
                measured=inspect(r["file"])
                row["objective"]=measured
                row["duration_in_tolerance"]=abs(measured["duration"]-suite["target"]["duration_seconds"])<=.5
            ratings=r.get("ratings")
            if ratings is not None:
                if set(ratings)!=criteria or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 1<=v<=5 for v in ratings.values()):
                    raise ValueError("Ratings require all criteria scored from 1 to 5")
                if not r.get("reviewer"):raise ValueError("Record reviewer for subjective ratings")
                row["ratings"]=ratings;row["reviewer"]=r["reviewer"]
                row["human_mean"]=round(sum(ratings.values())/len(criteria),2)
        rows.append(row)
    return {"schema":SCHEMA,"records":rows,
            "note":"No overall ranking generated: compare only matched cases with the same references, settings and review rubric. Unavailable runs are not scored."}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("suite");p.add_argument("records")
    a=p.parse_args();print(json.dumps(summarize(json.loads(Path(a.suite).read_text()),json.loads(Path(a.records).read_text())),ensure_ascii=False,indent=2))

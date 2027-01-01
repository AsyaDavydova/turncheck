"""Optional WebRTC VAD detector-only probe; never reports audible stop latency."""
from __future__ import annotations
import array
from importlib.metadata import version
import math
from pathlib import Path
import sys
from .core import CONDITIONS, check_manifest_files, read_pcm

def find_trigger(samples: list[int], rate: int, classify, *,
                 frame_ms: int = 20, consecutive: int = 3, arm_ms: int = 0) -> float | None:
    """First armed, consecutive voiced streak, timed at the end of its last frame."""
    if rate not in (8000,16000,32000,48000):
        raise ValueError("WebRTC VAD requires 8, 16, 32 or 48 kHz PCM")
    if frame_ms not in (10,20,30) or type(consecutive) is not int or consecutive < 1:
        raise ValueError("Frame must be 10/20/30 ms; consecutive must be positive")
    if type(arm_ms) is not int or arm_ms < 0 or arm_ms * rate >= len(samples)*1000:
        raise ValueError("Invalid arm time")
    frame_size=rate*frame_ms//1000
    streak=0
    for start in range(0,len(samples)-frame_size+1,frame_size):
        block=array.array("h",samples[start:start+frame_size])
        if sys.byteorder!="little":block.byteswap()
        speech=classify(block.tobytes())
        if start*1000/rate < arm_ms:
            streak=0
            continue
        streak=streak+1 if speech else 0
        if streak>=consecutive:
            return round((start+frame_size)*1000/rate,3)
    return None

def score_triggers(manifest: dict, triggers: dict) -> dict:
    if set(triggers)!=set(CONDITIONS):
        raise ValueError("All three detector runs must be present")
    onset=manifest["onset_ms"]
    end=onset+manifest["window_ms"]
    duration=1000*manifest["samples"]/manifest["sample_rate_hz"]
    for trigger in triggers.values():
        if trigger is not None and (isinstance(trigger,bool) or not isinstance(trigger,(int,float))
            or not math.isfinite(trigger) or not 0<=trigger<=duration):
            raise ValueError("Invalid trigger timestamp")
    wearer=triggers["wearer"]
    timely=wearer is not None and onset<=wearer<=end
    return {"wearer_timely_trigger":timely,
            "wearer_premature_trigger":wearer is not None and wearer<onset,
            "control_false_trigger":triggers["control"] is not None,
            "bystander_false_trigger":triggers["bystander"] is not None,
            "attributable_trigger":timely and triggers["control"] is None and triggers["bystander"] is None,
            "timely_trigger_latency_ms":round(wearer-onset,3) if timely else None}

def probe(manifest_path: Path, manifest: dict, *, mode: int=2, frame_ms: int=20,
          consecutive: int=3, arm_ms: int=0) -> dict:
    try:
        import webrtcvad
    except ImportError as exc:
        raise ValueError("Optional WebRTC VAD: install requirements-vad.txt") from exc
    if mode not in (0,1,2,3):
        raise ValueError("Mode must be 0..3")
    if arm_ms>manifest["onset_ms"]:
        raise ValueError("Arm no later than the interruption onset")
    check_manifest_files(manifest_path,manifest)
    triggers={}
    for condition in CONDITIONS:
        rate,samples=read_pcm(manifest_path.parent/manifest["files"][condition]["name"])
        if rate!=manifest["sample_rate_hz"] or len(samples)!=manifest["samples"]:
            raise ValueError("Fixture metadata does not match PCM recording")
        vad=webrtcvad.Vad(mode)
        triggers[condition]=find_trigger(samples,rate,lambda b:vad.is_speech(b,rate),
            frame_ms=frame_ms,consecutive=consecutive,arm_ms=arm_ms)
    return {"case_id":manifest["case_id"],"synthetic":manifest.get("synthetic",False),
            "engine":"WebRTC VAD","engine_version":version("webrtcvad-wheels"),
            "evaluation":"detector_only_not_audible_stop",
            "settings":{"mode":mode,"frame_ms":frame_ms,"consecutive":consecutive,"arm_ms":arm_ms},
            "triggers_ms":triggers,"score":score_triggers(manifest,triggers)}

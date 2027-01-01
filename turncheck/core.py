"""Pure-Python PCM fixture preparation and strict, paired interruption scoring."""
from __future__ import annotations
import array
import hashlib
import itertools
import json
import math
import statistics
import sys
import wave
from pathlib import Path

CONDITIONS = ("wearer", "control", "bystander")

def read_pcm(path: Path) -> tuple[int, list[int]]:
    with wave.open(str(path), "rb") as f:
        if f.getnchannels() != 1 or f.getsampwidth() != 2 or f.getcomptype() != "NONE":
            raise ValueError("Input must be uncompressed mono signed 16-bit PCM WAV")
        rate = f.getframerate()
        a = array.array("h", f.readframes(f.getnframes()))
    if sys.byteorder != "little":
        a.byteswap()
    if not a:
        raise ValueError("Empty WAV")
    return rate, list(a)

def write_pcm(path: Path, rate: int, data: list[int]) -> None:
    a = array.array("h", data)
    if sys.byteorder != "little":
        a.byteswap()
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(a.tobytes())

def _gain(db: float) -> float:
    if not math.isfinite(db) or not -80 <= db <= 30:
        raise ValueError("Gain must be finite and within -80..30 dB")
    return 10 ** (db / 20)

def mix(bed: list[int], voice: list[int], onset: int, gain_db: float) -> list[int]:
    if onset < 0 or onset + len(voice) > len(bed):
        raise ValueError("Voice must fit completely within the background")
    gain = _gain(gain_db)
    result = bed.copy()
    for i, x in enumerate(voice, onset):
        mixed = result[i] + round(x * gain)
        if not -32768 <= mixed <= 32767:
            raise ValueError("Mix would clip. Lower the voice gain or bed level.")
        result[i] = mixed
    return result

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build_fixture(bed: Path, wearer: Path, bystander: Path, out: Path,
                  *, case_id: str, onset_ms: int, window_ms: int,
                  wearer_gain_db: float = 0, bystander_gain_db: float = 0,
                  synthetic: bool = False) -> dict:
    if not case_id or not all(c.isalnum() or c in "-_" for c in case_id):
        raise ValueError("case id must be alphanumeric with '-' or '_'")
    rate, bg = read_pcm(bed)
    wrate, w = read_pcm(wearer)
    brate, b = read_pcm(bystander)
    if not rate == wrate == brate:
        raise ValueError("Inputs must have the same sample rate")
    if onset_ms < 0 or window_ms <= 0 or (onset_ms + window_ms) * rate > len(bg) * 1000:
        raise ValueError("Scoring window must fit inside the fixture")
    if not any(w) or not any(b):
        raise ValueError("Wearer and bystander stems must be non-silent")
    onset = round(onset_ms * rate / 1000)
    samples = {"wearer": mix(bg, w, onset, wearer_gain_db),
               "control": bg, "bystander": mix(bg, b, onset, bystander_gain_db)}
    out.mkdir(parents=True, exist_ok=True)
    targets = [out / f"{case_id}-{k}.wav" for k in CONDITIONS] + [out / "manifest.json"]
    if any(p.exists() for p in targets):
        raise FileExistsError("Output already exists; use a fresh fixture directory")
    manifest = {"schema": 1, "case_id": case_id, "synthetic": synthetic,
                "sample_rate_hz": rate, "samples": len(bg),
                "onset_ms": round(onset * 1000 / rate, 3),
                "window_ms": window_ms,
                "gains_db": {"wearer": wearer_gain_db, "bystander": bystander_gain_db},
                "files": {}}
    for condition, data in samples.items():
        path = out / f"{case_id}-{condition}.wav"
        write_pcm(path, rate, data)
        manifest["files"][condition] = {"name": path.name, "sha256": sha256(path)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest

def _num(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value

def score_case(manifest: dict, results: dict) -> dict:
    if manifest.get("schema") != 1:
        raise ValueError("Unsupported manifest schema")
    if set(results) != set(CONDITIONS):
        raise ValueError("All three conditions must be recorded exactly once")
    onset = _num(manifest["onset_ms"], "onset_ms")
    window = _num(manifest["window_ms"], "window_ms")
    duration = 1000 * _num(manifest["samples"], "samples") / _num(manifest["sample_rate_hz"], "sample_rate_hz")
    if not (0 <= onset < onset + window <= duration):
        raise ValueError("Invalid scoring window")
    stops = {}
    for condition in CONDITIONS:
        event = results[condition]
        if not isinstance(event, dict) or "stop_ms" not in event:
            raise ValueError(f"{condition}: explicit stop_ms (number or null) required")
        stop = event["stop_ms"]
        if stop is not None and not 0 <= _num(stop, "stop_ms") <= duration:
            raise ValueError(f"{condition}: stop_ms outside fixture")
        stops[condition] = stop
    positive = stops["wearer"]
    timely = positive is not None and onset <= positive <= onset + window
    premature = positive is not None and positive < onset
    # An observed stop anywhere in a control's fixture counts against attribution.
    control_stop = stops["control"] is not None
    bystander_stop = stops["bystander"] is not None
    retained = results["wearer"].get("first_word_retained")
    if retained is not None and not isinstance(retained, bool):
        raise ValueError("first_word_retained must be true, false or null")
    return {"case_id": manifest["case_id"], "synthetic": manifest.get("synthetic", False),
            "wearer_timely": timely, "wearer_premature": premature,
            "wearer_missed": not timely, "control_false_stop": control_stop,
            "bystander_false_stop": bystander_stop,
            "attributable_stop": timely and not control_stop and not bystander_stop,
            "latency_ms": round(positive-onset, 3) if timely else None,
            "first_word_retained": retained}

def summarize(cases: list[dict]) -> dict:
    if not cases:
        raise ValueError("At least one scored case required")
    if len({c["case_id"] for c in cases}) != len(cases):
        raise ValueError("Duplicate case IDs")
    groups = {}
    for synthetic, rows in itertools.groupby(sorted(cases, key=lambda c: c["synthetic"]),
                                                 key=lambda c: c["synthetic"]):
        rows = list(rows)
        delays = sorted(c["latency_ms"] for c in rows if c["attributable_stop"])
        labels = [c["first_word_retained"] for c in rows if c["first_word_retained"] is not None]
        groups["synthetic" if synthetic else "user_supplied"] = {
            "cases": len(rows),
            **{key: sum(c[key] for c in rows) for key in (
                "wearer_timely", "wearer_premature", "wearer_missed",
                "control_false_stop", "bystander_false_stop", "attributable_stop")},
            "attributable_stop_latency_ms": {
                "count": len(delays),
                "median": statistics.median(delays) if delays else None,
                "p95_nearest_rank": delays[math.ceil(.95 * len(delays)) - 1] if delays else None},
            "first_word_retained": {"verified": sum(labels), "labeled": len(labels)}}
    return groups

def check_manifest_files(manifest_path: Path, manifest: dict) -> None:
    for condition in CONDITIONS:
        entry = manifest["files"][condition]
        name = entry["name"]
        if Path(name).name != name:
            raise ValueError("Manifest filename must stay in its fixture directory")
        actual = sha256(manifest_path.parent / name)
        if actual != entry["sha256"]:
            raise ValueError(f"Fixture hash mismatch: {condition}")

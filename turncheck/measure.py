"""Measure sustained output silence from an isolated, aligned mono PCM recording.

This is an amplitude measurement, not speech recognition, and requires a
predeclared interval during which the agent should otherwise be speaking.
"""
from __future__ import annotations
import math
from pathlib import Path
from .core import CONDITIONS, read_pcm, sha256

def measure_stop(samples: list[int], rate: int, *, active_from_ms: int,
                 active_until_ms: int, quiet_ms: int = 160,
                 threshold_dbfs: float = -45, frame_ms: int = 10,
                 pre_active_ms: int = 100) -> float | None:
    if not isinstance(rate, int) or rate <= 0 or not samples:
        raise ValueError("Invalid recording sample rate or samples")
    dur_ms = len(samples) * 1000 / rate
    if not all(isinstance(v,int) and not isinstance(v,bool) for v in
               (active_from_ms, active_until_ms, quiet_ms, frame_ms, pre_active_ms)):
        raise ValueError("Time settings must be whole milliseconds")
    if not (0 < frame_ms <= 50 and quiet_ms >= frame_ms and
            pre_active_ms >= frame_ms and active_from_ms >= 0 and
            active_from_ms + pre_active_ms + quiet_ms <= active_until_ms <= dur_ms):
        raise ValueError("Invalid expected speaking interval or recording too short")
    if not math.isfinite(threshold_dbfs) or not -90 <= threshold_dbfs <= -5:
        raise ValueError("Silence threshold must be -90..-5 dBFS")
    if rate * frame_ms % 1000:
        raise ValueError("Sample rate and frame duration must yield whole samples")
    size = rate * frame_ms // 1000
    threshold = (32768 * 10 ** (threshold_dbfs / 20)) ** 2
    def audible(start):
        frame = samples[start:start+size]
        return len(frame) == size and sum(v*v for v in frame) / size >= threshold
    start = math.ceil(active_from_ms / frame_ms) * size
    end = (active_until_ms * rate) // 1000
    pre_count = math.ceil(pre_active_ms / frame_ms)
    quiet_count = math.ceil(quiet_ms / frame_ms)
    if start + (pre_count+quiet_count)*size > end:
        raise ValueError("Expected speaking interval too short after frame alignment")
    # Require actual audible output across the initial baseline. Missing recording
    # or a silent agent is invalid, never a successful early interruption.
    if not all(audible(start + i*size) for i in range(pre_count)):
        raise ValueError("No continuous audible output in initial calibration interval")
    quiet_start = None
    quiet_frames = 0
    for offset in range(start + pre_count*size, end-size+1, size):
        if audible(offset):
            quiet_start = None
            quiet_frames = 0
            continue
        if quiet_start is None:
            quiet_start = offset
        quiet_frames += 1
        if quiet_frames >= quiet_count:
            return round(quiet_start*1000/rate, 3)
    return None

def measure_conditions(manifest: dict, recordings: dict[str, Path], *,
                       active_from_ms: int, active_until_ms: int,
                       quiet_ms: int = 160, threshold_dbfs: float = -45,
                       frame_ms: int = 10, pre_active_ms: int = 100) -> dict:
    if set(recordings) != set(CONDITIONS):
        raise ValueError("Exactly three isolated speaker-output recordings are required")
    if manifest.get("schema") != 1:
        raise ValueError("Unsupported manifest")
    if active_from_ms + pre_active_ms > manifest["onset_ms"]:
        raise ValueError("Initial calibration must end before intended interruption")
    if active_until_ms < manifest["onset_ms"] + manifest["window_ms"] + quiet_ms:
        raise ValueError("Expected speaking interval must extend beyond scoring window by quiet_ms")
    if active_until_ms > 1000 * manifest["samples"] / manifest["sample_rate_hz"]:
        raise ValueError("Expected speaking interval exceeds fixture")
    out = {}
    for condition in CONDITIONS:
        rate, samples = read_pcm(recordings[condition])
        if rate != manifest["sample_rate_hz"]:
            raise ValueError(f"{condition}: recording rate differs from fixture")
        try:
            stop = measure_stop(samples, rate, active_from_ms=active_from_ms,
                active_until_ms=active_until_ms, quiet_ms=quiet_ms,
                threshold_dbfs=threshold_dbfs, frame_ms=frame_ms,
                pre_active_ms=pre_active_ms)
        except ValueError as exc:
            raise ValueError(f"{condition}: {exc}") from exc
        out[condition] = {"stop_ms":stop, "first_word_retained":None,
            "measurement": {"method":"isolated_output_rms", "recording_sha256":sha256(recordings[condition]),
                            "active_from_ms":active_from_ms, "active_until_ms":active_until_ms,
                            "quiet_ms":quiet_ms, "threshold_dbfs":threshold_dbfs,
                            "frame_ms":frame_ms, "pre_active_ms":pre_active_ms}}
    return out

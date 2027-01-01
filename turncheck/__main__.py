"""Run with python -m turncheck from the source directory."""
import argparse
import json
import math
from pathlib import Path
from .core import build_fixture, check_manifest_files, score_case, summarize, write_pcm
from .measure import measure_conditions
from .vad import probe

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def demo(out: Path):
    # Tones are only for exercising the plumbing, never a speech benchmark.
    source = out / "demo-stems"
    source.mkdir(parents=True, exist_ok=False)
    rate = 16000
    tone = lambda n, freq, amplitude: [round(amplitude*math.sin(2*math.pi*freq*i/rate)) for i in range(n)]
    write_pcm(source / "bed.wav", rate, tone(rate*3, 240, 350))
    write_pcm(source / "wearer.wav", rate, tone(rate//3, 430, 2500))
    write_pcm(source / "bystander.wav", rate, tone(rate//3, 620, 2500))
    fixture = out / "fixture"
    manifest = build_fixture(source/"bed.wav", source/"wearer.wav", source/"bystander.wav",
        fixture, case_id="synthetic-demo", onset_ms=1000, window_ms=500, synthetic=True)
    events = {"wearer": {"stop_ms": 1175, "first_word_retained": None},
              "control": {"stop_ms": None}, "bystander": {"stop_ms": None}}
    (out / "mock-events.json").write_text(json.dumps(events, indent=2) + "\n")
    return summarize([score_case(manifest, events)])

def demo_measure(out: Path):
    # Synthetic tones exercise capture scoring, including a false-stop control.
    demo(out)
    manifest = load(out / "fixture" / "manifest.json")
    rate = manifest["sample_rate_hz"]
    full = [round(3000*math.sin(2*math.pi*440*i/rate)) for i in range(rate*3)]
    cut = round(rate*1.17)
    stopped = full[:cut] + [0]*(len(full)-cut)
    results = {}
    for label, control_stops in (("attributable", False), ("confounded", True)):
        dst = out / label
        dst.mkdir()
        recordings = {}
        for condition, data in (("wearer", stopped), ("control", stopped if control_stops else full),
                                ("bystander", full)):
            path = dst / (condition+".wav")
            write_pcm(path, rate, data)
            recordings[condition] = path
        events = measure_conditions(manifest, recordings, active_from_ms=200, active_until_ms=2200)
        (dst/"measured-events.json").write_text(json.dumps(events, indent=2)+"\n")
        results[label] = score_case(manifest, events)
    return {"synthetic_only":True, "cases":results}

def main():
    p = argparse.ArgumentParser(description="Create matched audio conditions and score externally observed agent stops.")
    sub = p.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make")
    for name in ("bed", "wearer", "bystander", "out"):
        make.add_argument("--"+name, type=Path, required=True)
    make.add_argument("--case-id", required=True)
    make.add_argument("--onset-ms", required=True, type=int)
    make.add_argument("--window-ms", required=True, type=int)
    make.add_argument("--wearer-gain-db", type=float, default=0)
    make.add_argument("--bystander-gain-db", type=float, default=0)
    score = sub.add_parser("score")
    score.add_argument("manifest", type=Path)
    score.add_argument("events", type=Path)
    m = sub.add_parser("measure", help="Measure stops from isolated, time-aligned output WAVs")
    m.add_argument("manifest", type=Path)
    for name in ("wearer", "control", "bystander"):
        m.add_argument("--"+name, required=True, type=Path)
    m.add_argument("--active-from-ms", required=True, type=int)
    m.add_argument("--active-until-ms", required=True, type=int)
    m.add_argument("--quiet-ms", default=160, type=int)
    m.add_argument("--threshold-dbfs", default=-45, type=float)
    m.add_argument("--frame-ms", default=10, type=int)
    m.add_argument("--pre-active-ms", default=100, type=int)
    v = sub.add_parser("probe-vad", help="Run real WebRTC VAD on all three fixture inputs")
    v.add_argument("manifest", type=Path)
    v.add_argument("--mode", type=int, default=2, choices=range(4))
    v.add_argument("--frame-ms", type=int, default=20, choices=(10,20,30))
    v.add_argument("--consecutive", type=int, default=3)
    v.add_argument("--arm-ms", type=int, default=0)
    d2 = sub.add_parser("demo-measure")
    d2.add_argument("out", type=Path)
    d = sub.add_parser("demo")
    d.add_argument("out", type=Path)
    args = p.parse_args()
    try:
        if args.command == "make":
            result = build_fixture(args.bed, args.wearer, args.bystander, args.out,
                case_id=args.case_id, onset_ms=args.onset_ms, window_ms=args.window_ms,
                wearer_gain_db=args.wearer_gain_db, bystander_gain_db=args.bystander_gain_db)
        elif args.command == "score":
            manifest = load(args.manifest)
            check_manifest_files(args.manifest, manifest)
            measured = score_case(manifest, load(args.events))
            result = {"case": measured, "summary": summarize([measured])}
        elif args.command == "measure":
            manifest = load(args.manifest)
            check_manifest_files(args.manifest, manifest)
            result = measure_conditions(manifest,
                {k:getattr(args,k) for k in ("wearer","control","bystander")},
                active_from_ms=args.active_from_ms, active_until_ms=args.active_until_ms,
                quiet_ms=args.quiet_ms, threshold_dbfs=args.threshold_dbfs,
                frame_ms=args.frame_ms, pre_active_ms=args.pre_active_ms)
        elif args.command == "probe-vad":
            result = probe(args.manifest, load(args.manifest), mode=args.mode,
                frame_ms=args.frame_ms, consecutive=args.consecutive, arm_ms=args.arm_ms)
        elif args.command == "demo-measure":
            result = demo_measure(args.out)
        else:
            result = demo(args.out)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        p.exit(2, f"Error: {exc}\n")
if __name__ == "__main__":
    main()

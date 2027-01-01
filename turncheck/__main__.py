"""Run with python -m turncheck from the source directory."""
import argparse
import json
import math
from pathlib import Path
from .core import build_fixture, check_manifest_files, score_case, summarize, write_pcm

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
        else:
            result = demo(args.out)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        p.exit(2, f"Error: {exc}\n")
if __name__ == "__main__":
    main()

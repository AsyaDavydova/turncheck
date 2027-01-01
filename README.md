# TurnCheck

**Early release, v0.1.0 (experimental).** A dependency-free Python tool for preparing matched audio fixtures and evaluating interruption behavior in voice agents. Not a speech detection model, not a live-agent adapter.

## Why

A voice agent can stop its speech when a user interrupts, but an apparent successful stop may actually be caused by echo, noise or another person's speech. TurnCheck helps teams reproduce those failures using the same background in three test conditions:

- **wearer:** the intended speaker's utterance is mixed into a background;
- **control:** identical background, with no new wearer or bystander speech;
- **bystander:** a different speaker's utterance is mixed into the same background.

Each trio has a manifest (sample rate, onset, scoring window, relative gains, hashes). No API keys, upload, server or dependency on a specific AI vendor. Do not include personal speech recordings without permission.

This project is independently written and operates on audio files provided by the user.

## Quick start

Python 3.10+; no external packages needed.

```sh
python -m unittest discover -s tests -v
python -m turncheck demo ./scratch/demo
python -m turncheck score ./scratch/demo/fixture/manifest.json ./scratch/demo/mock-events.json
```

The demo uses simple synthetic tones and **mocked** stop events. It proves fixture/scoring mechanics only; it does not evaluate any speech model or hardware.

For actual authorized recordings, prepare 16-bit mono PCM WAV stems at the same sample rate. The bed should contain the expected ongoing background/echo; wearer and bystander stems start at the beginning of their respective WAV files. Choose a window where the agent should otherwise continue its answer.

```sh
python -m turncheck make --bed bed.wav --wearer intended.wav --bystander other.wav \
  --out scratch/case-01 --case-id case-01 --onset-ms 1000 --window-ms 500 \
  --wearer-gain-db -6 --bystander-gain-db -6
```

Run each WAV independently through the same voice system at the same starting state. Observe the **actual audible interruption**, not simply a detector event. Record the first unexpected stop (only one per case); use null if none occurred. Do not log an expected end of the agent's answer as a stop. A fixed speaking interval and aligned time origin are important. If the agent behaves stochastically, create multiple distinct trials; do not claim reproducibility of the target merely because the audio is reproducible.

Example JSON (times in milliseconds from start of fixture):

```json
{
  "wearer": {"stop_ms": 1175, "first_word_retained": true},
  "control": {"stop_ms": null},
  "bystander": {"stop_ms": null}
}
```

```sh
python -m turncheck score scratch/case-01/manifest.json events.json
```

A wearer stop is credited as attributable only if within the predeclared window, and both control conditions produced no unexpected stop. Counts for raw timely stops, missed stops, premature stops, false stops and first-word retention stay separate. Synthetic and user-supplied inputs are not pooled. First-word retention requires external annotation. Latency is descriptive, not a real-world accuracy estimate; confidence intervals and aggregate CI thresholding are future work.

## Limitations

- This CLI generates aligned files offline, not acoustic room impulse responses or live microphone playback.
- It does not identify a person, transcribe speech, or predict agent behavior.
- It does not automatically detect stops from captured speaker audio yet.
- The fixture hashes guarantee file integrity only, not validity of a recorded event.
- Stereo/resampling, acoustic calibration, repeated-trial aggregation UI and actual device validation are not in v0.1.
- Test result counts come from unit tests, not clinical or commercial performance.

## Community roadmap

1. Collect consented, license-compatible acoustic fixture examples and document how to reproduce them.
2. Add integration examples for open-source voice agents and a captured-output stop detector; keep true audible stops distinct from VAD callbacks.
3. Add a CI reporting format and versioned fixture manifests. Compare like-for-like data, preserving a holdout split.
4. Gather actual user feedback through public issues only after a reviewed release.

License: MIT (see [LICENSE](LICENSE)). Please review any recordings and metadata before sharing.

See [Russian guide](README.ru.md).

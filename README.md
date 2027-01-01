# TurnCheck

**Early release, v0.3.0 (experimental).** A dependency-free Python tool for preparing matched audio fixtures and evaluating interruption behavior in voice agents. Also measures sustained silence on isolated, time-aligned output recordings. Not a speech detection model or live-agent adapter.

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

## Measure an audible stop from output WAVs (new in v0.2)

The evaluator can now derive `stop_ms` from the **isolated agent speaker output** rather than requiring handwritten timestamps. First run the reproducible paired demonstration:

```sh
python -m turncheck demo-measure ./scratch/paired-demo
```

The synthetic output tone stops at 1170 ms. The wearer onset is 1000 ms.
- With no stop in the matched control or bystander recording, the attributable stop is true at 170 ms.
- With the same stop in the control, the wearer stop remains timely but attributable stop is false.

The demonstration measures transitions in generated audio, not a live speech model. To evaluate your own agent, capture three isolated output WAVs with the same sample rate and timeline as the fixture. Do not mix microphone or room sound into the output channel. Use a scripted answer expected to continue past the scoring window; set its expected-active interval in advance.

```sh
python -m turncheck measure scratch/case-01/manifest.json \
  --wearer output-wearer.wav --control output-control.wav --bystander output-bystander.wav \
  --active-from-ms 200 --active-until-ms 2200 > events.json
python -m turncheck score scratch/case-01/manifest.json events.json
```

Default: 10 ms RMS frames, -45 dBFS silence threshold, 160 ms sustained quiet, and a 100 ms initial audible calibration. Tune and freeze these settings using a clean reference recording before comparing systems. A missing or silent initial output fails calibration; a naturally ending answer must not be inside the expected-active interval. The recording hashes and measurement parameters are included in each measured event. No inferred first-word correctness: that remains external annotation.

## Probe a real local speech detector (new in v0.3)

WebRTC VAD is available as an **optional** dependency; the base CLI is still dependency-free.

```sh
python -m pip install -r requirements-vad.txt
python -m turncheck probe-vad scratch/case-01/manifest.json --mode 2 --arm-ms 500
```

Each condition uses a fresh instance of the real VAD. The probe reports the end of the first sequence of voiced frames, **not audible stop latency**. In particular, a VAD may react to both the intended speaker and the bystander; do not mistake speech activity for speaker attribution. It is possible to get a timely wearer detection and still fail the matched-control gate.

[Reproduced detector experiment](docs/webrtc-vad-baseline.md): four fixtures using generated speech, with a documented open VAD version and transparent negative results. This is an integration test, not proof of real-room performance or diversity of speaker identity.

## Limitations

- This CLI generates aligned files offline, not acoustic room impulse responses or live microphone playback.
- It does not identify a person, transcribe speech, or predict agent behavior.
- RMS measures sustained silence in isolated, aligned output; it cannot distinguish a long intentional pause, stream drop, cancellation or natural completion unless the experiment controls these. It is not VAD or speaker identification.
- The fixture hashes guarantee file integrity only, not validity of a recorded event.
- Stereo/resampling, acoustic calibration, repeated-trial aggregation UI and actual device validation are not in v0.3.
- Test result counts come from unit tests, not clinical or commercial performance.

## Community roadmap

1. Collect consented, license-compatible acoustic fixture examples and document how to reproduce them.
2. Add integration examples for open-source voice agents and validate captured-output measurement against human labels; keep true audible stops distinct from VAD callbacks.
3. Add a CI reporting format and versioned fixture manifests. Compare like-for-like data, preserving a holdout split.
4. Gather actual user feedback through public issues only after a reviewed release.

License: MIT (see [LICENSE](LICENSE)). Please review any recordings and metadata before sharing.

See [Russian guide](README.ru.md).

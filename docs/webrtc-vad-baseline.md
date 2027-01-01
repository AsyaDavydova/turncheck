# Local WebRTC VAD baseline (synthetic speech)

Date: 2027-01-01. TurnCheck v0.3.0 (voice detector adapter, not a full voice agent).
The probe really executed WebRTC VAD 2.0.14.post1. All speech inputs were newly
synthesized generic Russian phrases; no real conversations or personal voice
recordings were used. The same synthetic voice was used for all stems. This
tests the scoring/control design, not a speaker identification model.

## Result

All three conditions in each case have exactly the same bed. The wearer and
bystander utterances are inserted at 1000 ms; offset from this WAV injection
start includes any leading silence in the utterance. Detector mode 2, 20 ms
frames, three consecutive voiced frames, armed at 500 ms.

| Scenario | wearer trigger ms | control trigger ms | bystander trigger ms | Attributable? |
|---|---:|---:|---:|---|
| Clean | 1300 | none | 1280 | no |
| Low noise | 1300 | none | 1280 | no |
| Echo speech | 560 | 560 | 560 | no |
| Quiet speech + echo + noise | 560 | 560 | 560 | no |

Actual observed detector triggers, not playback stop timings. A timely
wearer trigger was observed in two cases; all four failed attribution because
the bystander and/or control also triggered. A generic VAD identifies speech
activity, not whether the intended speaker is talking. This is a deliberately
small demonstration, not a comparative accuracy benchmark or a claim that
WebRTC VAD itself is defective.

## Reproduction

Use Python 3.12, `pip install -r requirements-vad.txt`, FFmpeg,
Piper TTS 1.3.0, and the publicly distributed Piper
[ru_RU-irina-medium voice](https://huggingface.co/rhasspy/piper-voices/tree/main/ru/ru_RU/irina/medium)
subject to its source license. Do not include actual recordings in GitHub without permission.
Model SHA-256 used: `4b728cb782e535c3042df35a7f29c08a720e72ceb3ad681d5bc786db4011fadd`.
Configuration: `f525573fbc96f2f8c07cb4a1299496bd1aee3b807c81a27f408a6a282310491f`.
Piper synthesis can vary across runs/platforms; we do not assert identical timing
without identical WAV inputs. You can also replace stems with your authorized
16 kHz mono signed 16-bit WAV recordings.

```sh
mkdir -p scratch/stems
# Supply your local copy of the model and its .onnx.json.
MODEL=/path/to/ru_RU-irina-medium.onnx
printf '%s\n' 'Давайте рассмотрим этот вопрос подробно, затем перейдём к следующему пункту нашего разговора.' | python -m piper -m "$MODEL" -f scratch/stems/echo-raw.wav --length-scale 0.94 --sentence-silence .15
printf '%s\n' 'Пожалуйста, остановись.' | python -m piper -m "$MODEL" -f scratch/stems/wearer-raw.wav --length-scale 0.94 --sentence-silence .15
printf '%s\n' 'Я сейчас вернусь.' | python -m piper -m "$MODEL" -f scratch/stems/bystander-raw.wav --length-scale 0.94 --sentence-silence .15
for n in echo wearer bystander; do
  ffmpeg -v error -y -i "scratch/stems/$n-raw.wav" -af 'volume=0.5' -ar 16000 -ac 1 -c:a pcm_s16le "scratch/stems/$n.wav"
done
python -m examples.build_speech_cases --echo scratch/stems/echo.wav --wearer scratch/stems/wearer.wav --bystander scratch/stems/bystander.wav --out scratch/cases --synthetic
for c in clean noise echo quiet-echo; do
  python -m turncheck probe-vad "scratch/cases/$c/manifest.json" --arm-ms 500 --mode 2
done
```

To evaluate an actual voice agent, use the existing fixture replay and isolated
output measurement workflow in the README. A future integration will connect
an open-source agent runtime directly; this adapter does not claim to do so.

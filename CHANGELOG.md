# Changelog

## 0.3.0 — 2027-01-01
- Added optional WebRTC VAD integration and detector-only paired-control scoring.
- Added reproducible scenario builder and documented synthetic speech benchmark with negative results.
- Added 8 unit/integration checks; optional dependency is pinned and exercised in CI.

## 0.2.0 — 2027-01-01
- Added local RMS-based sustained-silence measurement from aligned isolated output WAVs.
- Measurement records threshold, timing parameters and file hashes.
- Rejects short recordings, missing initial output and incompatible sample rates.
- Added two measured synthetic examples showing an attributable and a confounded interruption.
- Added 14 tests, including intentional short-pause, late-end and control-stop cases. No live-agent or real hardware evaluation yet.

## 0.1.0 — 2027-01-01
- Matched audio fixtures, manifest hashes, counterfactual scoring, bilingual docs and 18 initial unit tests.

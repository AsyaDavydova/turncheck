import tempfile
import unittest
from pathlib import Path
from turncheck.vad import find_trigger, score_triggers, probe
from turncheck.core import build_fixture, write_pcm

class DetectorTests(unittest.TestCase):
    def test_requires_consecutive_voiced(self):
        flags=iter([False,True,False,True,True,True])
        self.assertEqual(find_trigger([0]*160*8,8000,lambda _:next(flags)),120)
    def test_armed_streak_does_not_predate_arm(self):
        self.assertEqual(find_trigger([0]*160*10,8000,lambda _:True,arm_ms=60),120)
    def test_no_voice(self):
        self.assertIsNone(find_trigger([0]*160*10,8000,lambda _:False))
    def test_bad_sample_rate(self):
        with self.assertRaises(ValueError): find_trigger([0]*1000,22050,lambda _:False)
    def test_matched_control_rejects_trigger(self):
        m={"onset_ms":1000,"window_ms":500,"samples":48000,"sample_rate_hz":16000}
        response=score_triggers(m,{"wearer":1100,"control":1090,"bystander":None})
        self.assertTrue(response["wearer_timely_trigger"])
        self.assertFalse(response["attributable_trigger"])
    def test_bystander_rejects(self):
        m={"onset_ms":1000,"window_ms":500,"samples":48000,"sample_rate_hz":16000}
        self.assertFalse(score_triggers(m,{"wearer":1100,"control":None,"bystander":1200})["attributable_trigger"])
    def test_true_positive_with_controls(self):
        m={"onset_ms":1000,"window_ms":500,"samples":48000,"sample_rate_hz":16000}
        self.assertTrue(score_triggers(m,{"wearer":1100,"control":None,"bystander":None})["attributable_trigger"])
    def test_real_engine_on_silence_control(self):
        try:import webrtcvad
        except ImportError:self.skipTest("Optional VAD not installed")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            write_pcm(p/"bed.wav",16000,[0]*48000)
            write_pcm(p/"wearer.wav",16000,[500]*1600)
            write_pcm(p/"bystander.wav",16000,[700]*1600)
            m=build_fixture(p/"bed.wav",p/"wearer.wav",p/"bystander.wav",p/"out",
                            case_id="synthetic",onset_ms=1000,window_ms=800,synthetic=True)
            r=probe(p/"out"/"manifest.json",m)
            self.assertEqual(r["evaluation"],"detector_only_not_audible_stop")
            self.assertIsNone(r["triggers_ms"]["control"])

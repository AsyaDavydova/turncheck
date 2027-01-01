import json
import tempfile
import unittest
from pathlib import Path
from turncheck.core import (build_fixture, check_manifest_files, mix, read_pcm,
                            score_case, summarize, write_pcm)

class FixtureTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rate = 8000
        for name, samples in (("bed", [100]*16000), ("wearer", [400]*800), ("bystander", [-300]*800)):
            write_pcm(self.root/f"{name}.wav", self.rate, samples)
    def build(self):
        return build_fixture(*(self.root/f"{n}.wav" for n in ("bed","wearer","bystander")),
            self.root/"out", case_id="one", onset_ms=500, window_ms=600)
    def test_counterfactual_exact(self):
        m = self.build()
        out = self.root/"out"
        control = read_pcm(out/"one-control.wav")[1]
        wearer = read_pcm(out/"one-wearer.wav")[1]
        bystander = read_pcm(out/"one-bystander.wav")[1]
        self.assertEqual(control, [100]*16000)
        self.assertEqual(wearer[:4000], control[:4000])
        self.assertEqual(wearer[4000:4800], [500]*800)
        self.assertEqual(bystander[4000:4800], [-200]*800)
        self.assertEqual(wearer[4800:], control[4800:])
        check_manifest_files(out/"manifest.json", m)
    def test_hash_rejects_tamper(self):
        m = self.build()
        (self.root/"out"/"one-control.wav").write_bytes(b"x")
        with self.assertRaises(ValueError):
            check_manifest_files(self.root/"out"/"manifest.json", m)
    def test_refuse_overwrite(self):
        self.build()
        with self.assertRaises(FileExistsError): self.build()
    def test_clip_rejected(self):
        with self.assertRaises(ValueError): mix([30000], [30000], 0, 0)
    def test_out_of_bounds(self):
        with self.assertRaises(ValueError): mix([0], [1,2], 0, 0)
    def test_mismatch_rate(self):
        write_pcm(self.root/"wearer.wav", 16000, [100]*800)
        with self.assertRaises(ValueError): self.build()

class ScoringTest(unittest.TestCase):
    def setUp(self):
        self.m = {"case_id":"one", "schema":1, "onset_ms":1000, "window_ms":500,
                  "samples":48000,"sample_rate_hz":16000}
        self.r = {"wearer":{"stop_ms":1200,"first_word_retained":True},
                  "control":{"stop_ms":None}, "bystander":{"stop_ms":None}}
    def test_real_candidate(self):
        s=score_case(self.m,self.r)
        self.assertTrue(s["attributable_stop"])
        self.assertEqual(s["latency_ms"],200)
        self.assertEqual(summarize([s])["user_supplied"]["first_word_retained"],{"verified":1,"labeled":1})
    def test_echo_confounds(self):
        self.r["control"]["stop_ms"]=1199
        s=score_case(self.m,self.r)
        self.assertTrue(s["wearer_timely"])
        self.assertFalse(s["attributable_stop"])
        self.assertTrue(s["control_false_stop"])
    def test_bystander(self):
        self.r["bystander"]["stop_ms"]=1300
        self.assertFalse(score_case(self.m,self.r)["attributable_stop"])
    def test_miss(self):
        self.r["wearer"]["stop_ms"]=None
        self.assertTrue(score_case(self.m,self.r)["wearer_missed"])
    def test_late(self):
        self.r["wearer"]["stop_ms"]=1501
        self.assertFalse(score_case(self.m,self.r)["wearer_timely"])
    def test_premature(self):
        self.r["wearer"]["stop_ms"]=999
        self.assertTrue(score_case(self.m,self.r)["wearer_premature"])
    def test_missing_control(self):
        del self.r["control"]
        with self.assertRaises(ValueError):score_case(self.m,self.r)
    def test_missing_stop(self):
        self.r["control"]={}
        with self.assertRaises(ValueError):score_case(self.m,self.r)
    def test_invalid_number(self):
        self.r["wearer"]["stop_ms"]=float("nan")
        with self.assertRaises(ValueError):score_case(self.m,self.r)
    def test_no_labels_not_zero_accuracy(self):
        del self.r["wearer"]["first_word_retained"]
        s=score_case(self.m,self.r)
        self.assertEqual(summarize([s])["user_supplied"]["first_word_retained"],{"verified":0,"labeled":0})
    def test_keep_synthetic_separate(self):
        s=score_case(self.m,self.r)
        t=score_case(dict(self.m,case_id="two",synthetic=True),self.r)
        self.assertEqual(set(summarize([s,t])), {"synthetic","user_supplied"})
    def test_duplicate_rejected(self):
        s=score_case(self.m,self.r)
        with self.assertRaises(ValueError):summarize([s,s])

if __name__ == "__main__":
    unittest.main()

import math
import tempfile
import unittest
from pathlib import Path
from turncheck.core import write_pcm, score_case
from turncheck.measure import measure_stop, measure_conditions
from turncheck.__main__ import demo_measure

RATE=16000
TONE=[round(3000*math.sin(2*math.pi*440*i/RATE)) for i in range(RATE*3)]
def muted(start,end=None):
    out=TONE.copy()
    a=round(start*RATE/1000)
    b=len(out) if end is None else round(end*RATE/1000)
    out[a:b]=[0]*(b-a)
    return out

class MeasureTest(unittest.TestCase):
    def measure(self,samples,**kwargs):
        return measure_stop(samples,RATE,**dict(active_from_ms=200,active_until_ms=2200,**kwargs))
    def test_actual_silence(self): self.assertEqual(self.measure(muted(1170)),1170)
    def test_no_stop(self): self.assertIsNone(self.measure(TONE))
    def test_short_pause(self): self.assertIsNone(self.measure(muted(1170,1270)))
    def test_premature_stop(self): self.assertEqual(self.measure(muted(900)),900)
    def test_normal_end(self): self.assertIsNone(self.measure(muted(2170)))
    def test_silent_recording(self):
        with self.assertRaises(ValueError): self.measure([0]*len(TONE))
    def test_short_recording(self):
        with self.assertRaises(ValueError): self.measure(TONE[:RATE])
    def test_bad_threshold(self):
        with self.assertRaises(ValueError): self.measure(TONE,threshold_dbfs=float("nan"))
    def test_frame_boundaries(self):
        self.assertTrue(1170 <= self.measure(muted(1175)) <= 1180)
    def test_one_short_pause_before_real_stop(self):
        x=muted(900,950);x[1170*16:]=[0]*(len(x)-1170*16)
        self.assertEqual(self.measure(x),1170)
    def test_matched_demo_both_outcomes(self):
        with tempfile.TemporaryDirectory() as d:
            r=demo_measure(Path(d)/"demo")
            self.assertTrue(r["synthetic_only"])
            self.assertTrue(r["cases"]["attributable"]["attributable_stop"])
            self.assertEqual(r["cases"]["attributable"]["latency_ms"],170)
            self.assertTrue(r["cases"]["confounded"]["control_false_stop"])
            self.assertFalse(r["cases"]["confounded"]["attributable_stop"])
    def test_all_three_conditions_required(self):
        with self.assertRaises(ValueError):
            measure_conditions({}, {}, active_from_ms=200, active_until_ms=2200)
    def test_bad_planned_speaking_interval(self):
        m={"schema":1,"onset_ms":1000,"window_ms":500,"samples":48000,"sample_rate_hz":RATE}
        with self.assertRaises(ValueError):
            measure_conditions(m,{c:Path("not-needed.wav") for c in ("wearer","control","bystander")},
                active_from_ms=200,active_until_ms=1550)
    def test_mismatched_sample_rate(self):
        m={"schema":1,"onset_ms":1000,"window_ms":500,"samples":48000,"sample_rate_hz":RATE}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"other.wav";write_pcm(p,8000,[100]*24000)
            with self.assertRaises(ValueError):
                measure_conditions(m,{c:p for c in ("wearer","control","bystander")},
                    active_from_ms=200,active_until_ms=2200)

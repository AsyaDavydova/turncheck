"""Build controlled matched fixtures from any authorized WAV stems.

The three input speech recordings are deliberately not bundled. Supply your own
consented or synthetic stems, with no leading silence if possible.
"""
import argparse
import random
from pathlib import Path
from turncheck.core import build_fixture, read_pcm, write_pcm

def build(echo, wearer, bystander, out, synthetic=False):
    rate,e=read_pcm(echo)
    wr,w=read_pcm(wearer);br,b=read_pcm(bystander)
    if not wr==br==rate==16000:
        raise ValueError("Use 16 kHz mono signed 16-bit PCM WAV stems")
    if len(w)>rate*3 or len(b)>rate*3:
        raise ValueError("Wearer and bystander stem must be no longer than three seconds")
    out.mkdir(parents=True,exist_ok=False)
    rng=random.Random(42)
    duration=rate*4
    noise=[rng.randint(-130,130) for _ in range(duration)]
    echo_bed=[round(e[i]*.30) if i<len(e) else 0 for i in range(duration)]
    scenarios={"clean":([0]*duration,0),"noise":(noise,0),
               "echo":(echo_bed,0),"quiet-echo":([v+n for v,n in zip(echo_bed,noise)],-12)}
    for case_id,(bed,gain) in scenarios.items():
        bed_path=out/(case_id+"-bed.wav")
        write_pcm(bed_path,rate,bed)
        build_fixture(bed_path,wearer,bystander,out/case_id,case_id=case_id,
                      onset_ms=1000,window_ms=800,wearer_gain_db=gain,
                      bystander_gain_db=gain,synthetic=synthetic)
def main():
    p=argparse.ArgumentParser()
    for name in ("echo","wearer","bystander","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--synthetic",action="store_true")
    a=p.parse_args();build(a.echo,a.wearer,a.bystander,a.out,a.synthetic)
if __name__=="__main__":main()

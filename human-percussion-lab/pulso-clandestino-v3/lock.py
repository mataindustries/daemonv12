"""Freeze the hand-drum strokes of bars 53-60, the window the EL ANTRO film is cut to.

usage: python lock.py V1_SESSION/build/report.json

V2 plays the strokes of V1 in this window (V2's measured cues sit within a few ms of V1's compiled strokes), so the
compiled V1 strokes are the exact timing. V3 may change how a stroke sounds. It may not move one."""
import json, sys
PPQ = 960; A, B = 52 * 4 * PPQ, 60 * 4 * PPQ
r = json.load(open(sys.argv[1])); out = {}
for p in r['parts']:
    out[p['id']] = [dict(tick=n['tick'], trigger=n['triggerTick'], art=n['articulation'], v=n['velocity'], sample=n['sample'], gain=n['gainDb'], rate=n['rate'],
                         gate=n['gateTicks'], release=n['releaseSeconds'], by=n['dampedBy']) for n in p['notes'] if A - 60 <= n['tick'] < B]
json.dump({'window': 'bars 53-60, 122 BPM, 960 ticks per beat; tick 0 is bar 1', 'silence_film_s': [6.5604, 7.3289], 'parts': out}, open('locked-53-60.json', 'w'), indent=0)
print({k: len(v) for k, v in out.items()})

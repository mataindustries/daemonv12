# MEINL HAND DRUM 001 against the original freestyle performance

The owner's freestyle take (`Small-handdrum.wav`, 38.4 s) was recorded apart from the articulation library. It is
the reference for what the drum sounds like when the owner simply plays it. To compare like with like, the instrument
plays the same performance: the freestyle is transcribed stroke by stroke into an instrument score, rendered through
DaemonV12 and measured against the original.

```bash
node human-percussion-lab/meinl-hand-drum-001/compare.ts SOURCES_DIR OUT_DIR
```

`compare.ts` writes three committed files, all deterministic: the same inputs give the same bytes.
- `comparison/freestyle-score.json`: the transcribed score, playable with `perform.ts`.
- `comparison/freestyle-transcription.json`: the decision and reason for every onset.
- `comparison/freestyle-metrics.json`: all the numbers below.

It also writes a private A/B audition: `OUT_DIR/freestyle-ab.mp3` holds the original at −6 dB, 1.5 s of silence,
then the instrument.

## Method

1. **Onsets.** The analysis finds 136 onsets in the freestyle with the library's own detector. 73 are clean strokes
   and 63 fall inside a ring.
2. **Transcription** (`lib/transcribe.ts`). Decisions come from what an onset did, never from how loud it was.
   - **A clean stroke** gets the articulation whose bank strokes it most resembles. This is the nearest centroid over
     six measured features: transient centroid, share above 2 kHz, body centroid, the two mode balances and the
     fundamental. Each feature is scaled by its spread within articulations.
   - **An onset inside a ring** is decided by its click and by its effect on the ring:
     - If the 80–1000 Hz band falls by 9 dB or more within 40 ms, the hand stayed on the head. A clear click (5 dB
       or more) makes it a muted stroke; a faint one makes it a silent damp.
     - A click weaker than 5 dB under the ring is left out.
     - Otherwise it is a stroke inside the ring, classified like the clean strokes.
   - **Roll strokes.** A stroke whose nearest match is `roll` but which is followed by more than 0.15 s of room takes
     the next-nearest articulation, because roll samples hold only 0.07–0.30 s of ring.
   - **Velocity** inverts the instrument's velocity law, so each stroke asks for the loudness measured at that moment
     in the recording.
   - **Timing** is kept to the tick: 0.52 ms at the transcription tempo of 120 BPM.
3. **Render.** The score plays with natural damping at −6 dB, because at the recorded level the library's sharper
   attacks would clip where strokes overlap. All measurements add the 6 dB back.
4. **Measures.** Both signals are mono, and events are measured exactly as in the analysis.
   - attack time: where the >2 kHz energy reaches half its maximum;
   - per-stroke loudness: K-weighted, from the onset to 150 ms or the next onset;
   - a 10 ms RMS envelope over the whole take, floored at the chain's noise floor;
   - octave spectra;
   - the onset detector run again on the render.

## Transcription

| | Events |
|---|---|
| clean strokes | 71 |
| strokes inside a ring | 44 |
| muted strokes (hand stays on the head) | 2 (4.76 s, 35.79 s) |
| omitted | 19 |
| **strokes played** | **117**, with 22 different samples |

- **Articulations:** center 87, edge 25, slap 3, mute 2.
- **Reassigned roll matches:** four strokes whose nearest match was `roll` (2.76, 3.43, 13.26 and 31.48 s) ring for
  0.17–0.37 s before the next stroke. They were played as `center` (three) and `slap`.
- **In range:** no stroke asked for a loudness outside the recorded range of its articulation (0 clamped louder, 0
  clamped softer). The compiler gave no warnings.

The 19 omitted onsets:
- **15 clicks too faint to be heard over the ring.** These are finger buzz and grace touches, with click strengths
  from −17.2 to +3.7 dB against the 5 dB threshold.
- **2 handling noises** at 37.36 and 38.35 s, as the take ends. They are unlike any articulation (distances 7.0 and
  7.6).
- **A grace touch** at 15.97 s, 22 ms before a stroke (distance 11.9).
- **One light stroke** at 6.56 s, just outside every articulation (distance 5.8 against a limit of 5).

## Results

| Measure | Freestyle | Instrument | Difference |
|---|---|---|---|
| Attack timing (117 strokes) | – | – | median \|Δ\| 1.18 ms; 90th percentile 5.8 ms; maximum 18.8 ms (multi-finger strokes and flams); signed median +1.04 ms |
| Per-stroke loudness | – | – | median \|error\| 0.29 dB (clean strokes 0.18, inside a ring 0.59, muted 0.13); 90th percentile 1.29 dB; maximum 3.36 dB; correlation 0.99 |
| Envelope, 10 ms RMS (3517 frames) | – | – | correlation 0.89; median \|Δ\| 2.5 dB; 58 % of frames within 3 dB; signed median −1.4 dB |
| Energy, unweighted RMS | −19.20 dBFS | −19.44 dBFS | −0.23 dB |
| Loudness range | 5.6 LU | 5.3 LU | −0.3 LU |
| Integrated loudness, K-weighted | −19.92 LUFS | −16.76 LUFS | +3.2 LU |
| Sample peak at the recorded level | −3.36 dBFS | +4.50 dBFS | +7.9 dB |
| Attack spectrum (median per stroke) | – | – | transient centroid +0.60 octave; share above 2 kHz +5.7 dB |
| Pitch of the open strokes (median) | – | – | +0.35 Hz |
| Onsets found by the detector | 136 | 128 | 11 of the 128 are extra: faint ticks inside samples (`center-3b` at +265 ms, `edge-2a`, `edge-2b`, `edge-3e`) |
| Before the first stroke | room tone, −66.1 dBFS | digital silence | – |

Octave spectra of the whole take, each band relative to the total (dB):

| Band (Hz) | 63 | 125 | 250 | 500 | 1 k | 2 k | 4 k | 8 k | 16 k |
|---|---|---|---|---|---|---|---|---|---|
| freestyle (original) | −33.1 | −0.5 | −14.2 | −12.7 | −20.6 | −27.5 | −31.3 | −31.7 | −44.9 |
| instrument | −21.9 | −2.3 | −11.3 | −5.5 | −15.2 | −20.2 | −21.6 | −24.1 | −39.3 |
| difference | +11.2 | −1.8 | +2.9 | +7.1 | +5.5 | +7.3 | +9.6 | +7.7 | +5.6 |

The same measure for every source recording, each over its whole length:

| Recording | 63 | 125 | 250 | 500 | 1 k | 2 k | 4 k | 8 k | 16 k |
|---|---|---|---|---|---|---|---|---|---|
| center | −22.4 | −1.5 | −12.8 | −6.9 | −17.1 | −22.4 | −23.7 | −25.3 | −37.7 |
| edge | −36.4 | −2.9 | −17.6 | −3.7 | −15.1 | −23.2 | −28.4 | −27.5 | −37.7 |
| muted | −16.8 | −4.3 | −6.7 | −4.9 | −15.2 | −16.8 | −19.3 | −22.4 | −35.8 |
| slap | −28.2 | −7.4 | −10.6 | −1.6 | −15.1 | −20.7 | −24.9 | −28.2 | −40.1 |
| body | −32.8 | −13.6 | −20.2 | −1.3 | −9.5 | −19.7 | −14.5 | −14.2 | −25.9 |
| rolls | −19.3 | −2.9 | −9.9 | −5.7 | −11.2 | −17.5 | −22.9 | −27.0 | −41.6 |
| grooves | −18.7 | −3.7 | −7.8 | −5.6 | −10.8 | −16.4 | −20.9 | −23.6 | −35.0 |
| **freestyle** | −33.1 | −0.5 | −14.2 | −12.7 | −20.6 | −27.5 | −31.3 | −31.7 | −44.9 |

## What the instrument reproduces

- **Timing.** Half the strokes speak within 1.2 ms of the player and nine in ten within 6 ms. The signed median is
  +1.0 ms: the library's clicks reach half their maximum about 1 ms after their marked onset. The largest
  differences are multi-finger strokes and flams, whose second contact the instrument does not repeat.
- **Dynamics.** Per stroke, the loudness the player produced is met within 0.3 dB (median), and the correlation over
  117 strokes is 0.99. The whole take's energy is within 0.23 dB and its loudness range within 0.3 LU. No stroke of
  the performance needed a level the library does not have.
- **The drum.** The open strokes match the freestyle's pitch within 0.35 Hz. The envelope follows the performance with
  a correlation of 0.89. The articulations the transcription needed (center, edge, slap, mute) were all in the library.

## What differs, and why

1. **The library session is brighter than the freestyle session.**
   - **Size:** the instrument has 5–10 dB more energy from 500 Hz up and 11 dB more at 63 Hz.
   - **Cause:** this is a difference between the recordings, not something the instrument adds. The freestyle is
     darker than every library take. That includes GROOVES, which was played as continuous patterns like a
     performance: at 500 Hz it is −12.7 dB against −5.6 dB, and at 4 kHz −31.3 dB against −20.9 dB.
   - **Effect:** K-weighting favours the brighter take, so the integrated loudness reads 3.2 LU higher at equal
     energy.
   - **No exact fix:** a filter search over highpass 0–125 Hz and lowpass 1–8 kHz found that only a highpass at 80 Hz
     helps, reducing the octave error from 7.10 to 6.99 dB. The difference is a broad shelf, which DaemonV12's
     highpass and lowpass cannot express.
   - **Not baked in:** matching the chain was tried and rejected, because it made the other measures worse. The bank
     keeps the library's own colour.
2. **Sharper attacks.**
   - The library strokes have a brighter contact: the transient centroid is 0.6 octave higher and the share above
     2 kHz 5.7 dB higher.
   - At the recorded level the instrument's peaks would be 7.9 dB higher than the player's at the same energy. This
     is one reason the instrument plays 8 dB under the recorded level by default, and why the comparison renders at
     −6 dB.
3. **Rings stop sooner.**
   - In the freestyle, light strokes played inside a ring often let it continue. With natural damping, the
     instrument's hand stops the ring over 90 ms at every head stroke. It shows in the envelope, whose median frame
     is 1.4 dB below the player's.
   - **In a score:** give the stroke that should ring on `ring: true`, or use `damping: "open"` for the passage and
     end it with `damp`.
4. **Partial damping becomes full damping.** At 4.76 s and 35.79 s the player's hand rested on the head and the ring
   dropped 11–12 dB without stopping. The instrument plays a muted stroke, which stops the ring.
5. **Ghost slaps decay faster.** The library's soft slaps were played in fast patterns and fall 20 dB within
   20–70 ms.
6. **No room tone.** The original has −66 dBFS of room between strokes; the instrument is silent there.

## Conclusion

The instrument follows a real performance by its owner closely in the dimensions a score controls: timing to about
a millisecond, dynamics to a fraction of a dB, and the drum's own pitch and articulations. It sounds like the same
drum recorded in the library session, which is brighter and has crisper attacks than the freestyle session.

Two differences are choices a composer makes in the score rather than limits of the bank: whether a ring continues
under ghost strokes (`ring: true`), and how hard the hand damps. The other two need a new recording. Partial damping
would need the owner to record resting-hand strokes. The freestyle's colour would need either a library recorded in
that session or a shelving EQ in the engine.

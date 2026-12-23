# EL TAMBOR MANDA V2

104 BPM, B Dorian, son clave 3-2, 68 bars, 2:38. The title is the rule: every entrance, stop and change in the band is
the answer to a stroke of the drum. Once, in bars 44-48, the band refuses. The drum stops playing, lets it run, and shuts
it down with one stroke on bar 49.

V1 is a separate, finished record and nothing here changes it. V2 keeps its tempo, clave, tumba/conga/quinto groove, title
melody and clave break. The General MIDI band is gone; no SoundFont is used.

## Who plays

| Part | Source |
|---|---|
| tumba, conga, quinto, bombo, clave, el golpe | the owner's drum, [MEINL HAND DRUM 001](../meinl-hand-drum-001/README.md) v1.0.0, in different tunings |
| bass | Signature Rack `living-bass`, doubled by the owner's hummed bass |
| "tres machine" | Signature Rack `mechanical-orchestra`, tine and bar |
| reed | Timbre Lab `breath-reed` |
| coro, "nada me para", "uh", mouth percussion | the owner's voice |

The words "el tambor manda" were never recorded. `voice.py` assembles them from syllables the owner did record ("mataruido",
"nada me para") and gives them the melody with the WORLD vocoder. No other voice, clone or voice model is involved. "Manda"
reads clearly; "tambor" is the weaker word, and a real take of the title would replace it.

## Form

| Bars | |
|---|---|
| 1-4 | Orden: three strokes, silence, "¡man-da!" |
| 5-12 | Marcha: the drum calls in the bass (7) and the tres machine (9), then stops them (12) |
| 13-20 | Tema: the coro; the reed is called in at 16 |
| 21-28 | Cambio: a drum call before each harmony change |
| 29-36 | El Mando: the band copies what the drum plays |
| 37-43 | Mambo |
| 44-48 | the band disobeys |
| 49 | **El golpe** (1:50.769), then silence |
| 50-60 | one voice admits it; the full coro returns at 53 |
| 61-68 | last call, clave break, last stroke; one slap cuts off the reed |

Bar *n* starts at (*n* − 1) × 240/104 seconds. `score.py` writes every drum call with its bar, beats and times to
`score/calls.json`, and `deliver.py` turns that into a CSV for video sync.

## Rebuild

Needs Node 22, ffmpeg, Python 3 with `numpy scipy soundfile pyworld`, the drum's bank WAVs installed (see its README) and
the owner's private voice recordings, whose SHA-256 are checked before use.

```bash
export MATARUIDO_HUMAN_SOURCES=/path/to/recordings
./render.sh OUT_DIR
python3 voices.py OUT_DIR
python3 mix.py OUT_DIR
python3 check.py OUT_DIR
python3 deliver.py OUT_DIR V1.mp3
```

Audio stays out of git: this repository is public and the recordings are private.

Master: −12.1 LUFS, −1.0 dBTP. Stems share one gain (−5.4 dB) and sum to the mix before the master's limiter.

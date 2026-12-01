# CUMBIA DEL AIRE · Climate Shift original commercial soundtrack

An original Mexican tropical cumbia in the spirit of the electric coastal dance bands of the 1970s, composed to the final Climate Shift picture. It has a combo organ with a hook from the first frame, a melodic electric bass, a dry güiro, hand congas, timbales with cáscara and fills, cowbell, and a clean guitar with requinto answers.

**Listen first:** [commercial, 25 s (MP3)](delivery/commercial/CUMBIA-DEL-AIRE_25s_audition_320k.mp3) · [extended, 82.9 s (MP3)](delivery/extended/CUMBIA-DEL-AIRE_extended_audition_320k.mp3)

**Status:** one production pass and one bounded refinement pass are done. Work has stopped for the owner's listening review. Nothing in ENM Studio was changed or rendered.

| | |
|---|---|
| Picture | Climate Shift, final Blender production (ENM Studio PRISM round 2, `33e7c39`): 750 frames at 30 fps, **exactly 25.000 s** |
| Tempo · key | 120 BPM (one beat = 15 frames) · A minor with harmonic-minor colour, relative C major in the bridge |
| Commercial master | 24-bit / 48 kHz WAV, 1,200,000 samples, **-14.0 LUFS**, **-1.5 dBTP** (FFmpeg reads -1.4), LRA 2.0 LU |
| Extended master | 24-bit / 48 kHz WAV, 82.900 s, -14.0 LUFS, -1.5 dBTP |
| Sound sources | Seven original instrument models in this folder, plus the DaemonV12 Timbre Lab hand skin for the congas. No samples, recordings, loops or SoundFonts |

## The music

**The hook (bars 1-4, F0-F239).** The organ starts on the first frame, with the band on the same downbeat. The hook is one bouncy cell, *A-E-A then up to C*, sung three times down the chords Am, G and F. Each time it ends differently: first a falling answer, then a G#-A-B turn, then a quarter-note-triplet cadence C-B-G#-E onto a held A. The cadence's harmonic-minor colour (G# over E7, C over E7) is the coastal-cumbia flavour. The cell is short enough to hum after one listen, and it comes back in every section.

**The groove.** It is built the way a 1970s cumbia band locks in:

- **Güiro:** *chaaa-ka-ka* on every beat. A long down-stroke, then two flicks, with the last one leaning late.
- **Bass:** root on 1 and fifth on 3, with ghosted octaves on the off-beats. Chromatic approaches walk into each new chord (F#→G, G#→A).
- **Congas:** a conga and tumba tumbao. Palm, tap and slap, then the open tones on 4 and 4-and that pull the bar round.
- **Rhythm guitar:** muted chord chucks on every off-beat, with ghost up-strokes.
- **Timbalero:** plays the cowbell in the hooks and cáscara in the bridge and breakdown. Their fills mark the picture's turns.

Every player has a seeded feel. The bass sits a few milliseconds behind, the güiro's flick leans late, the tumba pushes, and the organist anticipates syncopations, lifts off short notes and crushes grace notes into the long ones. Nothing is quantized except the picture accents.

**Form against the picture.**

| Bars | Frames | Picture | Music |
|---|---|---|---|
| 1-2 | F0-F119 | sun-blasted window unit, stuffy room | the hook, organ and rhythm section |
| 3-4 | F120-F239 | old units out, new head assembles, outdoor unit assembles, fan starts | the timbalero joins on the removal. The cadence's triplet lands on the window seal (F160). A guitar harmonic marks the status light (F184). A requinto answer climbs through the outdoor assembly, then a **timbal triplet lands its second stroke on the fan start (F230)** |
| 5 (2/4) | F240-F269 | section cut, rooms read | **corte**: an A7 hit for the whole band on the cut, then near-silence with one slow güiro scrape and an organ run up into... |
| 6-7 | F270-F389 | cooling airflow | ...the **cool bridge** (Dm7 G7, Cmaj7 E7). The organ unfurls F-A-D as the living-room ribbons open (F278). The guitar echoes it, shorter, as the bedroom follows (F306) |
| 8-9 | F390-F509 | season change, lamps, warm airflow | the **warm bridge** (F G, E7sus4 E7). The hook cell returns low and round on warm flute stops exactly at the season change (F390). It leaps up as the lamps come on, and a bass roll rolls along the floor with the warm ribbons (F438) |
| 10-11 | F510-F629 | energy model | **breakdown**. It starts heavy, with thumbed bass and low stabs on the cut. When the feed narrows (F550) everything thins to one high organ note, a thread. The guitar gathers the outdoor heat, then the timbalero builds |
| 12-13 | F630-F749 | golden-hour hero, branding | **the hook returns** on the cut. The band plays the hook's triplet cadence in unison and lands on **Am6/9 at F720**, ringing to digital silence by the last frame |

The single 2/4 bar is what makes the form fit. With it, the heating, energy and hero cuts all land on downbeats, and the music still phrases in two-bar units. Full table with measured onsets: [reports/SYNC.md](reports/SYNC.md). **14 of 18 accents are within one frame of their picture event, and all 18 are within two.**

**Voice-over room.** The energy breakdown sits 3-5 LU below the hook, under the two copy cards. If a voice-over is added over the hero line, duck stems 01 (organ lead) and 05 (requinto) by 4-6 dB. The rhythm section and the chords carry the ending.

## Extended arrangement (82.9 s, same composition)

| Time | Section |
|---|---|
| 0:00 | intro: percussion first, then bass and guitar; the timbalero and an organ run call the band in |
| 0:04 | hook |
| 0:12 | hook again, with the requinto doubling a sixth below |
| 0:20 | corte (2/4) |
| 0:21 | bridge, cool to warm |
| 0:29 | hook |
| 0:37 | four-bar breakdown (heavy, thread, lean, build) |
| 0:45 | solos: four bars of requinto in thirds, four bars of hot organ climbing to A6 |
| 1:01 | corte |
| 1:02 | bridge |
| 1:10 | last hook, requinto harmony |
| 1:18 | the same ending as the commercial; the last chord rings out to 1:22.9 |

## Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Exact-duration commercial soundtrack, 24-bit WAV | [`delivery/commercial/CUMBIA-DEL-AIRE_25s_master_48k24.wav`](delivery/commercial/CUMBIA-DEL-AIRE_25s_master_48k24.wav) (25.000 s, 48 kHz) |
| 2 | 320 kbps MP3 audition | [`delivery/commercial/CUMBIA-DEL-AIRE_25s_audition_320k.mp3`](delivery/commercial/CUMBIA-DEL-AIRE_25s_audition_320k.mp3) |
| 3 | Extended 60-90 s arrangement | [`delivery/extended/`](delivery/extended): 24-bit WAV master and 320 kbps MP3 |
| 4 | Isolated stems | [`delivery/commercial/stems/`](delivery/commercial/stems) (10 × 24-bit WAV) · [`delivery/extended/stems/`](delivery/extended/stems) (10 × 24-bit FLAC, lossless). Each stem includes its own reverb share. Summed at unity, the stems equal the pre-master mix (scale in [QA.md](reports/QA.md)) |
| 5 | Editable score and deterministic reproduction code | [`cumbia/score.py`](cumbia/score.py) (the score, every note, as code) · [`score/`](score): JSON score with written and performed notes, MIDI (as written and as played, with chords, sections and sync markers), an ABC lead sheet, the conga rack scores · [`build.py`](build.py) |
| 6 | Instrument and source provenance | [`reports/PROVENANCE.md`](reports/PROVENANCE.md) · [`reports/provenance.json`](reports/provenance.json) (hashes of every source, input and output) |
| 7 | Frame-accurate synchronization report | [`reports/SYNC.md`](reports/SYNC.md) |
| 8 | Technical audio QA | [`reports/QA.md`](reports/QA.md) · [`reports/qa.json`](reports/qa.json) · [`reports/mix-sheet-commercial.png`](reports/mix-sheet-commercial.png) |

## Instruments

| Part | Instrument |
|---|---|
| Organ (lead and chords) | **Órgano Costeño**, an original model of a transistor combo organ. Free-running divider oscillators, 16'/8'/4'/2' flute, reed and string stops, one shared analog vibrato around 6.4 Hz that held notes lean into (±11 to ±21 cents), key click and contact bounce, and a swell pedal into a small tube amp |
| Bass | **Bajo Costeño**, a finger-played electric bass. A waveguide string per string (four of them) with flat-wound losses, bridge pickup and fingertip noise, through a tube bass amp |
| Guitars | **Guitarra Costa**, a clean single-coil electric guitar on the same waveguide. Six strings, pick, muted chucks, strums across the strings and harmonics, with spring reverb and a short tape echo on the requinto |
| Güiro | ridge-by-ridge stick model into gourd resonances |
| Timbales | membrane and metal-shell modal model: open, rimshot, cáscara, muffled |
| Cowbell, kick | modal cencerro tuned to E5; felt pedal kick |
| Congas | DaemonV12 **Timbre Lab `organic-percussion/skin`**, a physical hand-on-skin model with open, slap, bass, tap and mute strokes. It runs unchanged through the Signature Rack via [`rack-bridge.ts`](rack-bridge.ts) |

The Living Bass and the Composer Kit patches were considered and not used. They are synthesizer and machine voices, and the brief asks for a warm fingered electric bass and a 1970s band. Paleo Lab and the Daemon Crate are private and not in this repository. The unmerged Fable electro-lab and sound-lab branches hold a motif layer, a crush processor and coin and grind instruments, none of them a band instrument. *Cumbia para los marcianos* was not found in either repository or in the connected Drive, so nothing from it was used.

## Mix and master

- **Balance:** each track is set to a loudness target, with the organ melody on top and the bass next. Stereo is placed like a band on a stage: rhythm guitar and congas left, güiro, timbales and requinto right, organ and bass centred. Correlation is 0.90 and a mono fold-down loses 0.3 LU.
- **Space:** a plate for the organ and timbales, a spring and a short tape echo for the guitars, a small room for everyone.
- **Master chain:** glue compression (about 2.5 dB), gentle tape saturation, a small low-shelf and air shelf, and an oversampled true-peak limiter (0.2 dB mean when active).
- **Phone speakers:** the bass is played near the bridge and carries a harmonic layer (170 Hz-1.2 kHz), so its line survives small speakers. Through a simulated phone speaker it measures -17.9 LU against the mix, up from -22.8 before the refinement pass.

## Refinement pass (what changed after the first full render)

1. **The corte was missing its bass note.** An octave double-stop choked the low A after 1 ms, so the bass now mutes per string, like a real one.
2. **Organ phrasing:** short hook notes are slightly detached, the bounce, and the long peaks get crushed grace notes.
3. **Phone translation:** pluck and pickup positions moved toward the bridge, plus the harmonic layer and a 200 Hz trim.
4. **True-peak margin:** the ceiling moved from -1.2 to -1.5 dBTP, so the MP3s stay at or below -1.1 dBTP too.
5. **Balance and sound:** the open guitar strums at the corte and ending were brought down to sit with the band. The image was widened a little, and the top end opened where it was too dark.

## Reproduce

From the repository root. You need Python 3.13 with NumPy, SciPy and Numba, Node 22 and FFmpeg. Matplotlib is only needed for the mix sheet.

```bash
python3 production/cumbia-del-aire/build.py NEW_DIR
```

```bash
python3 production/cumbia-del-aire/qa.py NEW_DIR PATH/TO/enm-studio/projects/enm-sandbox/climate-shift/gate-02/event-map.json --repeat ANOTHER_BUILD_DIR
```

```bash
python3 production/cumbia-del-aire/report.py NEW_DIR PATH/TO/enm-studio/projects/enm-sandbox/climate-shift .
```

A build takes about a minute on four cores. Two independent builds gave byte-identical files, all 24 of them: masters, MP3s, stems and FLACs. To change the music, edit [`cumbia/score.py`](cumbia/score.py) and rebuild.

## Limitations and owner decisions

- **The producer cannot hear.** The musical descriptions here state intent. The numbers are measurements. Whether it grooves, whether the hook sticks and whether the band convinces as a 1970s record needs the owner's ears.
- **The synthesized band is the biggest risk.** Every instrument is modelled in code, with no recordings. If a part sounds artificial, the score and the instrument parameters are editable.
- **`panel_dock` lands two frames early on purpose.** The hook resolves on the bar line at F180, and the status light at F184 gets its own guitar harmonic. Moving the resolution would break the bar.
- **Timbre Lab instruments are documented as not approved and not frozen.** The congas depend on `timbre-lab/skin.ts` at the recorded hash.
- **Clearance:** the melody was written from scratch. A melody-similarity or musicologist check is still advisable before broadcast.
- **If the film is retimed,** update the sync flags in `cumbia/score.py`, rebuild, and re-run `qa.py` against the new event map.

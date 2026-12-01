# CUMBIA DEL AIRE · Frame-accurate synchronization report

Picture: Climate Shift, the final approved Blender production (ENM Studio OPERATION PRISM, round 2), which carries the Gate 02 event map unchanged. 30 fps, 750 frames, F0-F749.

## Grid

- **Picture duration: 25.000 s = 750 frames = 1,200,000 samples at 48 kHz (1,600 samples per frame).** The commercial master is exactly that long.
- **Tempo 120 BPM:** one beat = 15 frames = 24,000 samples; one sixteenth = 3.75 frames; one bar = 60 frames.
- **One 2/4 bar (the corte, F240-F269)** puts every remaining picture beat boundary on a downbeat: F390 (heating), F510 (energy), F630 (hero). Without it the season change would fall on beat 3.

| Picture beat | Frames | Music |
|---|---|---|
| summer_strain | F0-F119 | bars 1-2: the hook (A minor), band from the first frame |
| equipment_replacement | F120-F239 | bars 3-4: hook restated as the timbalero joins; cadence; requinto answer; timbal triplet into the fan |
| zoned_cooling | F240-F389 | corte (2/4 A7 hit and organ run), then bars 6-7: the cool bridge (Dm7 G7, Cmaj7 E7) |
| zoned_heating | F390-F509 | bars 8-9: the warm bridge (F G, E7sus4 E7), hook cell low and round |
| energy_demand | F510-F629 | bars 10-11: breakdown in A minor; the "thread"; timbal build |
| finished_house | F630-F749 | bars 12-13: the hook returns; unison triplet cadence; Am6/9 on F720 rings to the end |

## Sync gestures

*Scheduled* is where the score puts the gesture (exact; humanisation never moves a sync note). *Measured* is the onset found in the delivered stem (the 50 % point of the rise of the gesture's own band: a narrow band around its written pitch, the bass's finger noise, or 1.5-9 kHz for timbales). Offsets are measured minus picture, so positive = sound after picture.

| Event | Picture | Bar · beat | Gesture (instrument) | Scheduled | Measured | Offset |
|---|---|---|---|---|---|---|
| `summer_exterior` | F0 (0.000 s) | bar 1 beat 1 | first hook note A5 with the band downbeat (organ) | F0.00 | F0.17 | +6 ms (+0.17 fr) |
| `legacy_fans_slow` | F120 (4.000 s) | bar 3 beat 1 | hook restated as the timbalero joins (rimshot + cowbell) (organ) | F120.00 | F120.04 | +1 ms (+0.04 fr) |
| `window_seal` | F160 (5.333 s) | bar 3 beat 3.67 | quarter-note-triplet G#5 of the cadence (light floods the floor) (organ) | F160.00 | F160.06 | +2 ms (+0.06 fr) |
| `panel_dock` | F182 (6.067 s) | bar 4 beat 1 | hook resolves to A5 on the bar line (organ) | F180.00 | F180.04 | -65 ms (-1.96 fr) |
| `head_ready` | F184 (6.133 s) | bar 4 beat 1.25 | guitar harmonic "ting" E6/A5 (status light) (gtr_lead) | F183.75 | F183.74 | -8 ms (-0.26 fr) |
| `fan_start` | F230 (7.667 s) | bar 4 beat 4.33 | second stroke of the timbal triplet fill; bass climbs E-G-G# (timbales) | F230.00 | F230.01 | +0 ms (+0.01 fr) |
| `section_cut` | F240 (8.000 s) | bar 5 (2/4) beat 1 | A7 ensemble hit (corte): rimshot, bass, organ and guitar (timbales) | F240.00 | F239.88 | -4 ms (-0.12 fr) |
| `living_cool` | F278 (9.267 s) | bar 6 beat 1.5 | bridge melody unfurls F5-A5-D6 (organ) | F277.50 | F277.53 | -16 ms (-0.47 fr) |
| `bedroom_cool` | F306 (10.200 s) | bar 6 beat 3.5 | guitar echoes the unfurl, shorter (B4-D5-G5) (gtr_lead) | F307.50 | F307.47 | +49 ms (+1.47 fr) |
| `season_change` | F390 (13.000 s) | bar 8 beat 1 | warm registration, hook cell low (C5); harmony moves to F (organ) | F390.00 | F390.03 | +1 ms (+0.03 fr) |
| `lamps_on` | F414 (13.800 s) | bar 8 beat 2.5 | hook cell leaps up to F5 (organ) | F412.50 | F412.53 | -49 ms (-1.47 fr) |
| `living_heat` | F438 (14.600 s) | bar 8 beat 4.25 | bass roll G-A-B-D rolls along the floor (bass) | F438.75 | F438.81 | +27 ms (+0.81 fr) |
| `bedroom_heat` | F456 (15.200 s) | bar 9 beat 1.5 | guitar answer C5-E5-A5 (gtr_lead) | F457.50 | F457.48 | +49 ms (+1.48 fr) |
| `energy_cut` | F510 (17.000 s) | bar 10 beat 1 | energy break: heavy thumbed A1 and low organ stabs (the heavy feed draws from F514) (bass) | F510.00 | F510.07 | +2 ms (+0.07 fr) |
| `heat_pump_comparison` | F550 (18.333 s) | bar 10 beat 3.67 | stabs stop; one thin high E6 "thread" enters (organ) | F550.00 | F549.94 | -2 ms (-0.06 fr) |
| `outdoor_heat_gathered` | F562 (18.733 s) | bar 10 beat 4.5 | guitar arpeggio gathers into the next bar (gtr_lead) | F562.50 | F562.47 | +16 ms (+0.47 fr) |
| `reduced_demand_settle` | F584 (19.467 s) | bar 11 beat 2 | soft guitar dyad A4/E5 settles (gtr_lead) | F585.00 | F585.00 | +33 ms (+1.00 fr) |
| `hero_cut` | F630 (21.000 s) | bar 12 beat 1 | hook returns, full band downbeat (rimshot, bass, organ A5) (timbales) | F630.00 | F630.00 | -0 ms (-0.00 fr) |
| `button` | F720 (button) | bar 13 beat 3 | final Am6/9 hit, rings to the last frame (organ) | F720.00 | F720.02 | - |

**14 of 18 gestures are within one frame of their picture event; all 18 are within two frames.** The few between one and two frames sit on the musical grid on purpose:

- `lamps_on` (-1.5 fr): the hook cell leaps on the "and" of beat 2. Moving it to the picture would break the cell's rhythm.
- `bedroom_cool`, `bedroom_heat` (+1.5 fr): answers on an off-beat, slightly after the picture, which reads as a response.
- `panel_dock` (-2 fr): the hook resolves on the bar line (F180), two frames before the front panel docks. The status light (`head_ready`, F184) gets its own guitar harmonic, exact to a quarter frame.

## Picture events carried by the music rather than a dedicated accent

The brief asked for musical support, not a sound effect per animation event. These events are covered by the phrase around them:

| Event | Frame | Why no separate accent |
|---|---|---|
| `interior_cut` | F72 | mid-phrase cut (F72): the hook keeps running across it; a hit here would break the first phrase |
| `legacy_release` | F124 | inside the removal gesture that starts on the bar 3 downbeat (F120), 4 frames earlier |
| `heater_release` | F130 | covered by the same removal phrase (hook restated, timbalero in) |
| `window_close_start` | F146 | covered by the hook cadence that lands its triplet on the seal (F160) |
| `plate_seat` | F166 | part of the indoor assembly that resolves on the bar 4 downbeat (F180) |
| `body_hook` | F176 | part of the same assembly phrase |
| `outdoor_cut` | F188 | falls inside the guitar "ting" and requinto answer; no extra accent needed |
| `outdoor_base_seat` | F198 | the requinto lick climbs through the outdoor assembly (F187-F225) |
| `cabinet_seat` | F216 | same requinto answer; the band saves its accent for the fan |
| `lineset_rise` | F216 | same as cabinet_seat (same frame) |
| `equipment_latch` | F230 | same frame as fan_start (F230): the timbal triplet hits it |
| `rooms_read` | F268 | the corte's breath (F240-F269) leaves the reveal silent but for one güiro scrape |
| `resistance_draw` | F514 | four frames after the energy cut (F510), which the heavy bar lands on |
| `resistance_reference` | F534 | held by the heavy bar; copy "Electric resistance heat" F534-F549 has the space |
| `last_picture_frame` | F749 | the final Am6/9 rings from F720 and fades to digital silence by F749.4 |

## Voice-over room

- The energy beat (F510-F629) is a breakdown about 3-5 LU below the hook. The copy windows "Electric resistance heat" (F534-F549) and "Heat pump" (F566-F629) sit over it.
- Over the hero line ("Room-by-room comfort. Year-round.", F630-F749) the full band plays. If a voice-over is added there, duck stems 01 (organ lead) and 05 (requinto) by 4-6 dB; the rhythm section and the chords carry the cue.

Measured with `qa.py`. Picture frames from `climate-shift/gate-02/event-map.json`, which PRISM carries unchanged.

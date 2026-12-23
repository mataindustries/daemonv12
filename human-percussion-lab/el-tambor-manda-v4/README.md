# EL TAMBOR MANDA V4: the voices, restored

Same record as [V3](../el-tambor-manda-v3): same score, takes, timing, instruments, 76 bars, 2:54. Only the treatment of the voices changed. V3 and the frozen drum release are not touched; ten of the fifteen stems are V3's own.

## Where the hiss came from

| Suspect | Finding |
| --- | --- |
| Recording noise floor | Innocent: flat hiss at -64 dBFS, 58 dB under the sung voice (4-16 kHz in the gap before "tam", bar 3) |
| Compression raising it | **The main cause.** Levelling and doubling the takes cost 12 dB of that distance, the two compressors 5 more |
| High-frequency excitation | **The second cause, and the whole story for the whispers.** V3 lifted 3 kHz and 6-7 kHz, cut the whispers below 220 Hz, and the master lifted the top again: whispers ended 4-6 dB brighter than he made them |
| Reverb | Small: 0.6 dB, but it held the hiss through the gaps |
| Pitch shifting | Innocent for the title (PSOLA; harmonicity of the 5-11 kHz band unchanged). "Nada me para" went through a vocoder, whose breath is synthetic: replaced with his own waveform |
| Breath, sibilance | The title has no s. The peaks are the t's, and the whispers, which are nothing but breath |

In all, 58 dB of voice over hiss became 38.

## What was done

- `restore.py`: denoises each raw recording at the source, learning the hiss from its own silences. Never more than 14 dB (10 for whispers and mouth), and any bin that is clearly voice is passed untouched. While he sounds, what is removed is at or below the noise floor and his level moves by less than 0.01 dB.
- `voices.py`: V3's voices from the restored recordings. Pitch and pulses are still read from the untouched ones. Between syllables a fader ride of 10 dB.
- `mix.py`: one chain each for lead, coro, shouts, "nada me para", ad-libs, whispers, whispered shaker and mouth, with a de-esser that acts only when the top stands out from the body; the reverb is fed without the top. Mode A reproduces V3's vocal stems to -300 dB, which is the proof that nothing else moved.
- B is the transparent version. **C, the master**, also gives back the chest that V3 cut (+3 dB below 210 Hz on the lead) and lets the top settle.

`check.py` compares versions at the moments that matter, `deliver.py` writes the files, `verify.py` checks the delivered files themselves.

## Run

    export MATARUIDO_HUMAN_SOURCES=DIR            # the private recordings
    bash ../el-tambor-manda-v3/render.sh V3_OUT   # V3, for its instruments and its mix
    python3 voices.py V3_OUT OUT
    python3 mix.py V3_OUT OUT BC
    python3 check.py V3_OUT OUT BC
    python3 deliver.py V3_OUT OUT C
    python3 verify.py V3_OUT OUT C

No audio is kept in this repository.

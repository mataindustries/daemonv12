"""Minimal Standard MIDI File (type 1) writer for the score and the performance. No dependencies."""
from __future__ import annotations

import struct

PPQ = 480
GM_DRUM = {('guiro', 'long'): 74, ('guiro', 'short'): 73, ('guiro', 'up'): 73,
           ('congas', 'conga', 'open'): 63, ('congas', 'conga', 'slap'): 62, ('congas', 'conga', 'mute'): 62,
           ('congas', 'conga', 'bass'): 62, ('congas', 'conga', 'tap'): 62, ('congas', 'tumba', 'open'): 64,
           ('congas', 'tumba', 'bass'): 64, ('timbales', 'macho'): 65, ('timbales', 'hembra'): 66,
           ('timbales', 'cascara'): 75, ('cowbell',): 56, ('kick',): 36}
PROGRAM = {'organ': 17, 'organ_comp': 17, 'bass': 33, 'gtr_rhythm': 27, 'gtr_lead': 27}


def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F)); n >>= 7
    return bytes(reversed(out))


def _track(events: list[tuple[int, bytes]]) -> bytes:
    events.sort(key=lambda e: (e[0], 0 if e[1][0] & 0xF0 == 0x80 else 1))
    data = b''; last = 0
    for tick, msg in events:
        data += _vlq(tick - last) + msg; last = tick
    data += _vlq(0) + b'\xFF\x2F\x00'
    return b'MTrk' + struct.pack('>I', len(data)) + data


def _meta(kind: int, payload: bytes) -> bytes:
    return bytes([0xFF, kind]) + _vlq(len(payload)) + payload


def drum_note(part: str, art: str, p: dict) -> int:
    if part == 'congas':
        return GM_DRUM.get(('congas', p.get('drum', 'conga'), art), 63)
    if part == 'timbales':
        return GM_DRUM[('timbales', 'cascara')] if art == 'cascara' else GM_DRUM[('timbales', p.get('drum', 'macho'))]
    if part == 'guiro':
        return GM_DRUM[('guiro', art or 'long')]
    return GM_DRUM[(part,)]


def write(path: str, title: str, bars, sections, markers, parts: dict, timing: str):
    """parts: {name: [(start_beats, dur_beats, pitch, vel, art, p)]}; timing 'score' or 'performance' (title only)."""
    tb = lambda b: int(round(b * PPQ))
    conductor = [(0, _meta(0x03, f'{title} ({timing})'.encode())), (0, _meta(0x51, struct.pack('>I', 500000)[1:]))]
    prev = None
    for b in bars:
        if b.beats != prev:
            conductor.append((tb(b.start), _meta(0x58, bytes([b.beats, 2, 24, 8])))); prev = b.beats
        for off, sym in b.chords:
            conductor.append((tb(b.start + off), _meta(0x01, f'chord {sym}'.encode())))
    for s in sections:
        conductor.append((tb(s['start_beat']), _meta(0x06, s['label'].encode())))
    for beat, label in markers:
        conductor.append((tb(beat), _meta(0x06, f'sync {label}'.encode())))
    conductor.append((0, _meta(0x59, bytes([0, 1]))))  # A minor
    tracks = [_track(conductor)]
    ch = 0
    for name, notes in parts.items():
        drum = name in ('guiro', 'congas', 'timbales', 'cowbell', 'kick')
        c = 9 if drum else ch
        if not drum:
            ch = ch + 1 if ch + 1 != 9 else ch + 2
        ev = [(0, _meta(0x03, name.encode()))]
        if not drum:
            ev.append((0, bytes([0xC0 | c, PROGRAM.get(name, 0)])))
        for start, dur, pitch, vel, art, p in notes:
            key = drum_note(name, art, p) if drum else int(round(pitch))
            v = max(1, min(127, int(round(vel * 127))))
            t0 = tb(start); t1 = max(t0 + 1, tb(start + dur))
            ev.append((t0, bytes([0x90 | c, key, v]))); ev.append((t1, bytes([0x80 | c, key, 0])))
        tracks.append(_track(ev))
    hdr = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), PPQ)
    with open(path, 'wb') as f:
        f.write(hdr + b''.join(tracks))

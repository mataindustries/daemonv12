"""Numeric test vectors only. Run with python -B -m unittest discover -s tools -p test_hf_audit.py."""
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from hf_audit import analyze, db, main, peak4, read_parts, soften
from hf_stems import compare, ordered


def probe(hz, sr=44100):
    return np.sin(2*np.pi*hz*np.arange(sr)/sr)[:, None]


def alias_probe(hz):
    # EL TAMBOR MANDA V3 tumba drive, isolated from EQ and squeeze.
    def drive(x):
        k = 10**(8/20)
        return .55*x + .45*np.tanh(k*x)/k**.55
    x = .8*probe(hz)[:, 0]
    y = signal.resample_poly(drive(signal.resample_poly(x, 4, 1)), 1, 4)
    def third(z):
        spectrum = abs(np.fft.rfft(z * np.hanning(len(z))))
        return db(spectrum[min(3*hz, 44100-3*hz)]/spectrum[hz])
    return third(drive(x)), third(y)


class Audit(unittest.TestCase):
    def test_alias_and_harmonic(self):
        native, oversampled = alias_probe(9000)
        self.assertGreater(native, -35)
        self.assertLess(oversampled, native-40)
        self.assertAlmostEqual(*alias_probe(3000), delta=.2)

    def test_peak_and_rails(self):
        x = np.tile([.8, .8, -.8, -.8], 1000)[:, None]
        self.assertGreater(peak4(x), 1.1)
        self.assertEqual(analyze(x, 44100)['near_rail'], 0)
        x[1] = 1
        self.assertEqual(analyze(x, 44100)['at_or_over_fs'], 1)

    def test_power_and_persistence(self):
        for sr in (44100, 48000):
            x = .01*probe(9000, sr)
            a = analyze(np.hstack([x, -x]), sr)
            self.assertAlmostEqual(a['band_rms_dbfs'][-1], -43.01, places=2)
            self.assertAlmostEqual(a['highest_local_p10_dbfs'], -43.01, places=2)
            x[sr//10:] = 0
            self.assertEqual(analyze(x, sr)['highest_local_p10_dbfs'], -180)

    def test_accumulation(self):
        x, y = probe(9000), probe(11000)
        self.assertAlmostEqual(compare([x, y], 44100)['stems'][0]['mute_delta'], -3.01, places=2)
        self.assertAlmostEqual(compare([x, x], 44100)['stems'][0]['mute_delta'], -6.02, places=2)

    def test_attack_tail_and_link(self):
        x = .001*probe(11000)
        x[16000:16400] *= 500
        x = np.hstack([x, -x/2])
        y = soften(x, 44100, 3, -42)
        np.testing.assert_array_equal(x[16000:17400], y[16000:17400])
        np.testing.assert_allclose(y[:, 0], -2*y[:, 1], atol=1e-10)
        self.assertAlmostEqual(db(np.linalg.norm(y[-8000:])/np.linalg.norm(x[-8000:])), -3, delta=.02)
        low = .003*probe(500)
        self.assertLess(np.max(abs(soften(low, 44100, 3, -42)-low)[100:-100]), 1e-6)

    def test_silence_and_guardrails(self):
        x = np.zeros((44100, 2))
        np.testing.assert_array_equal(soften(x, 44100, 3, -42), x)
        with self.assertRaises(ValueError):
            soften(x, 44100, 7, -42)

    def test_quiet_windows(self):
        bed = .001*probe(9000)
        hits = probe(11000)
        hits[22050:] = 0
        report = compare([bed, hits], 44100)
        self.assertLess(report["stems"][0]["quiet_delta"], -90)
        self.assertAlmostEqual(report["stems"][1]["quiet_delta"], 0, places=3)

    def test_io(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'source.wav'
            wavfile.write(p, 44100, np.zeros(16, dtype='int16'))
            before = p.read_bytes()
            with patch.object(sys, 'argv', ['audit', str(p), '--preview', str(p)]):
                with self.assertRaises(FileExistsError):
                    main()
            self.assertEqual(before, p.read_bytes())
            part = Path(d)/'test.part1of2.wav'
            part.write_bytes(before)
            with self.assertRaises(ValueError):
                ordered(d+'/test*')
            wavfile.write(Path(d)/'test.part2of2.wav', 48000, np.zeros(16, dtype='int16'))
            with self.assertRaises(ValueError):
                read_parts(ordered(d+'/test*'))

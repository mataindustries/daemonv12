"""Offline, read-only HF audit unless a new float WAV is explicitly requested."""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile


def read_parts(paths):
    chunks = []
    for path in paths:
        name = str(Path(path).resolve(strict=True))
        info = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries',
            'stream=sample_rate,channels', '-of', 'json', name])
        stream = json.loads(info)['streams'][0]
        fmt = int(stream['sample_rate']), stream['channels']
        if fmt[0] < 32000 or fmt[1] not in (1, 2) or (chunks and fmt != previous):
            raise ValueError('Require matching mono/stereo at 32 kHz or higher')
        raw = subprocess.check_output([
            'ffmpeg', '-v', 'error', '-xerror', '-i', name, '-map', '0:a:0',
            '-f', 'f32le', '-'])
        x = np.frombuffer(raw, '<f4').reshape(-1, fmt[1])
        if not len(x) or not np.isfinite(x).all():
            raise ValueError('Empty or nonfinite input')
        chunks.append(x)
        previous = fmt
    return np.concatenate(chunks), fmt[0]


def db(amplitude):
    return 20 * np.log10(np.maximum(amplitude, 1e-9))


def peak4(x):
    # Overlap by more than the polyphase kernel, including across FLAC parts.
    peak = np.max(np.abs(x))
    for start in range(0, len(x), 131072):
        left = max(0, start - 32)
        up = signal.resample_poly(x[left:start+131072+32], 4, 1, axis=0,
                                  window=('kaiser', 9.0))
        i = (start - left) * 4
        peak = max(peak, np.max(np.abs(up[i:i+4*131072])))
    return float(peak)


def bands(x, sr):
    n = round(.05 * sr)
    w = signal.windows.hann(n, sym=False)
    freq = np.fft.rfftfreq(n, 1 / sr)
    rows = []
    for start in range(0, len(x), 128*n):
        a = x[start:start+128*n]
        frames = np.pad(a, ((0, -len(a) % n), (0, 0))).reshape(-1, n, x.shape[1])
        p = np.abs(np.fft.rfft(frames * w[None, :, None], axis=1))**2
        p = p.mean(axis=2) * 2 / (n * (w @ w))
        rows.append(np.stack([p[:, (freq >= lo) & (freq < hi)].sum(axis=1)
                              for lo, hi in [(3000, 6000), (6000, 10000),
                                             (10000, 16000), (6000, 16000)]], axis=1))
    return np.concatenate(rows)


def analyze(x, sr):
    p = bands(x, sr)
    hf = db(np.sqrt(p[:, -1]))
    windows = np.lib.stride_tricks.sliding_window_view(hf, min(20, len(hf)))
    floor = np.percentile(windows, 10, axis=1)
    hot = int(floor.argmax())
    # EQ stress proxy, relative to unweighted 3-16 kHz power.
    power = p.mean(axis=0)
    stressed = power[0]*10**.3 + power[1]*10**.6 + power[2]
    return dict(seconds=len(x)/sr, rate=sr, channels=x.shape[1],
                sample_dbfs=float(db(np.abs(x).max())), peak4_dbfs=db(peak4(x)),
                at_or_over_fs=int((np.abs(x) >= 1).sum()),
                near_rail=int((np.abs(x) >= 1-1/32768).sum()),
                band_order_hz=["3000-6000", "6000-10000", "10000-16000", "6000-16000"],
                band_rms_dbfs=db(np.sqrt(power)).tolist(),
                hf_p10_p50_p95=np.percentile(hf, [10, 50, 95]).tolist(),
                hf_fraction_above_minus50=float(np.mean(hf > -50)),
                highest_local_p10_dbfs=float(floor[hot]), start_s=hot*round(.05*sr)/sr,
                bright_car_3_16_dbfs=float(db(np.sqrt(stressed))))


def soften(x, sr, cut, threshold):
    """Linked, zero-phase HF attenuation in quiet tails. No normalization."""
    if not (0 < cut <= 6 and -100 <= threshold <= -20):
        raise ValueError('cut must be (0, 6] dB and threshold -100 to -20 dBFS')
    hp = signal.firwin(129, 7000, fs=sr, pass_zero=False).astype('f')
    high = signal.oaconvolve(x, hp[:, None], mode='same', axes=0)
    n = round(sr * .005)
    def envelope(a):
        padded = np.pad(np.abs(a).max(axis=1), (0, -len(a) % n))
        return db(padded.reshape(-1, n).max(axis=1))
    level, top = envelope(x), envelope(high)
    strength = np.clip((threshold - top) / 12, 0, 1)
    # Protect the file start, strong peaks and rises in either detector.
    attack = (np.diff(level, prepend=-200) > 6) | (np.diff(top, prepend=-200) > 6)
    protect = ndimage.maximum_filter1d((attack | (level > -18)).astype(int),
                                       15, origin=4, mode='nearest')
    strength[protect > 0] = 0
    gain = 10**(-cut * ndimage.uniform_filter1d(strength, 5, mode='nearest') / 20)
    y = x.copy()
    for start in range(0, len(x), 262144):
        end = min(len(x), start+262144)
        g = np.interp(np.arange(start, end)/n, np.arange(len(gain))+.5, gain)
        y[start:end] += high[start:end] * (g[:, None] - 1)
    return y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parts', nargs='+', help='one recording, ordered parts')
    parser.add_argument('--preview', type=Path, help='new float WAV only')
    parser.add_argument('--cut', type=float, default=3)
    parser.add_argument('--threshold', type=float, default=-42)
    args = parser.parse_args()
    x, sr = read_parts(args.parts)
    result = {'input': analyze(x, sr)}
    if args.preview:
        if args.preview.suffix.lower() != '.wav':
            parser.error('use a new .wav path')
        y = soften(x, sr, args.cut, args.threshold)
        result['preview'] = analyze(y, sr)
        with args.preview.open('xb') as out:
            wavfile.write(out, sr, y.astype('f'))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

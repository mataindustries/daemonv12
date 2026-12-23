"""Back to the raw recordings: take away the preamp's hiss, and nothing else.

Every recording has the same flat white hiss, about -64 dBFS, and seconds of silence to learn it from. The denoiser is
deliberately timid: a Wiener-type gain (log-MMSE, decision-directed) that is run forwards and backwards in time, keeping the
larger gain, so consonants keep their attack, and that never pulls any bin down by more than FLOOR dB, so a little of the
room stays and nothing turns to water. `python3 restore.py` prints what was removed and whether any voice went with it.
"""
import hashlib, os, sys
import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import istft, stft, butter, sosfiltfilt
from scipy.special import exp1

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '../el-tambor-manda-v3'), os.path.join(HERE, '../el-tambor-manda-v2')]
import take
from voice import SHA as SHA2, SR

SHA = {**SHA2, 'El-tambor-manda.wav': take.SHA}
# role: STFT size, deepest cut in dB. Whispers are noise themselves: shorter windows and a shallower cut
OVER = 2.2          # judge against a slightly louder noise than measured, so pure hiss sinks evenly instead of sparkling
ROLES = {'voice': (2048, 14.0), 'whisper': (1024, 10.0), 'mouth': (512, 10.0)}


_raw = {}
def raw(name):
    if name in _raw: return _raw[name]
    path = os.path.join(os.environ.get('MATARUIDO_HUMAN_SOURCES', 'human-sources'), name)
    if hashlib.sha256(open(path, 'rb').read()).hexdigest() != SHA[name]: raise SystemExit(f'{name}: not the original recording')
    x, sr = sf.read(path); assert sr == SR and x.ndim == 1
    _raw[name] = x; return x


def quiet(x, hop=441):
    """Sample mask of the stretches where nobody makes a sound for 300 ms around."""
    n = len(x) // hop; e = 10 * np.log10((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-14); q = maximum_filter1d(e, 31)
    m = np.repeat(q < np.percentile(q, 1) + 8, hop); return np.pad(m, (0, len(x) - len(m)))


def gains(P, N, floor, alpha):
    """Log-MMSE gain with decision-directed a-priori SNR along time. P: power (bins, frames), N: noise power (bins, 1)."""
    G = np.empty_like(P); gam = np.minimum(P / N, 1e4); prev = np.maximum(gam[:, 0] - 1, 0); lo = 10 ** (-floor / 20)
    for t in range(P.shape[1]):
        xi = np.maximum(alpha * prev + (1 - alpha) * np.maximum(gam[:, t] - 1, 0), 10 ** -2.5)
        v = np.maximum(xi / (1 + xi) * gam[:, t], 1e-6); g = np.minimum(xi / (1 + xi) * np.exp(.5 * exp1(v)), 1.0); prev = g ** 2 * gam[:, t]; G[:, t] = np.maximum(g, lo)
    return G


def denoise(x, role):
    n, floor = ROLES[role]; hop = n // 4; mask = quiet(x); k = dict(fs=SR, window='hann', nperseg=n, noverlap=n - hop)
    _, tt, X = stft(x, **k); P = np.abs(X) ** 2; fr = np.clip((tt * SR).astype(int), 0, len(x) - 1); N = np.mean(P[:, mask[fr]], 1, keepdims=True)
    N = OVER * uniform_filter1d(N, 9, axis=0) + 1e-20; a = .97 if role == 'voice' else .96
    G = np.maximum(gains(P, N, floor, a), gains(P[:, ::-1], N, floor, a)[:, ::-1])
    soft = np.exp(uniform_filter1d(uniform_filter1d(np.log(G), 5, axis=0), 3, axis=1))         # neighbours agree: no lone twinkling bins
    sure = np.clip((10 * np.log10(P / N + 1e-12) - 9) / 6, 0, 1)                              # but whatever is clearly voice is left alone, untouched
    G = soft ** (1 - sure)
    _, y = istft(X * G, **k); return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]


_clean = {}
def clean(name, role='voice'):
    if (name, role) not in _clean: _clean[name, role] = denoise(raw(name), role)
    return _clean[name, role]


def report(job):
    name, role = job; x, y = raw(name), clean(name, role); r = x - y; m = quiet(x); h = 441; n = len(x) // h
    rm = lambda v: 10 * np.log10((v ** 2).mean() + 1e-20); fr = lambda v: (v[:n * h].reshape(n, h) ** 2).mean(1); ex = 10 * np.log10(fr(x) + 1e-14); loud = ex > np.percentile(ex, 97) - 20
    hp = butter(4, 4000, 'highpass', fs=SR, output='sos'); K = lambda v: (lambda p: (np.log(p.mean(1)) - np.log(p).mean(1)).mean())(np.abs(stft(v, fs=SR, nperseg=1024)[2])[20:-20] ** 2 + 1e-20)
    qx, qy = x[m], y[m]; pk = np.argsort(np.diff(ex))[-12:] + 1; burst = np.median([10 * np.log10(fr(sosfiltfilt(hp, y))[i] / fr(sosfiltfilt(hp, x))[i]) for i in pk])
    return (f'{name:22s} {role:8s} noise {rm(qx):6.1f} -> {rm(qy):6.1f} dBFS | removed while he is sounding {10 * np.log10(fr(r)[loud].mean()):6.1f} dBFS | change of his level {10 * np.log10(fr(y)[loud].mean() / fr(x)[loud].mean()):+.3f} dB'
            f' | consonant attacks above 4k {burst:+.2f} dB | twinkle {K(qy) / K(qx):.2f} (1 = plain noise)')


JOBS = [('El-tambor-manda.wav', 'voice'), ('El-tambor-manda.wav', 'whisper'), ('Nada-me-para.wav', 'voice'), ('Uh-adlib.wav', 'voice'), ('MOUTH-PERCUSSION.wav', 'mouth')]
if __name__ == '__main__':
    from multiprocessing import Pool
    with Pool(4) as p:
        for s in p.imap(report, JOBS): print(s)

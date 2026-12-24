"""Compare aligned stems in memory. Each argument is a glob for one stem."""
import argparse
import glob
import json
from pathlib import Path
import re

import numpy as np

from hf_audit import bands, db, read_parts


def ordered(pattern):
    paths = glob.glob(pattern)
    if not paths:
        raise ValueError(f'No matches for {pattern}')
    parts = [re.search(r'\.part(\d+)of(\d+)\.', p) for p in paths]
    if len(paths) == 1 and not parts[0]:
        return paths
    if not all(parts) or len({Path(p).name.split(".part")[0] for p in paths}) != 1:
        raise ValueError("Use one stem per pattern")
    indices = [tuple(map(int, m.groups())) for m in parts]
    if sorted(indices) != [(i+1, len(paths)) for i in range(len(paths))]:
        raise ValueError('Missing or duplicate parts')
    return [p for _, p in sorted(zip(indices, paths))]


def compare(stems, sr):
    total = sum(stems)
    power = bands(total, sr)[:, -1]
    baseline = float(db(np.sqrt(power.mean())))
    quiet = power <= np.percentile(power, 25)
    bed = float(db(np.sqrt(power[quiet].mean())))
    result = []
    for x in stems:
        p = bands(x, sr)[:, -1]
        muted = bands(total-x, sr)[:, -1]
        result.append(dict(hf_rms=float(db(np.sqrt(p.mean()))),
                           hf_p10=float(db(np.sqrt(np.percentile(p, 10)))),
                           quiet_delta=float(db(np.sqrt(muted[quiet].mean()))) - bed,
                           mute_delta=float(db(np.sqrt(muted.mean()))) - baseline))
    return dict(quiet_rms=bed, sum_hf_rms=baseline, stems=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('patterns', nargs='+')
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--duration', type=float)
    args = parser.parse_args()
    stems = []
    for pattern in args.patterns:
        x, sr = read_parts(ordered(pattern))
        if stems and (sr, x.shape) != fmt:
            parser.error('Stems must be aligned and have identical formats and lengths')
        fmt = sr, x.shape
        a = round(args.start * sr)
        b = len(x) if args.duration is None else a + round(args.duration * sr)
        if not 0 <= a < b <= len(x):
            parser.error('Invalid time range')
        stems.append(x[a:b])
    report = compare(stems, sr)
    for entry, pattern in zip(report["stems"], args.patterns):
        entry["pattern"] = pattern
    print(json.dumps(report, indent=2))

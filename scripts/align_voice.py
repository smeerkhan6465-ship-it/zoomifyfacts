#!/usr/bin/env python3
"""Voice-over timing without whisper: find the pauses in the recording and snap beats to them.

The words come from the AI listening to the voice-over itself (Gemini / Claude can hear an uploaded audio file);
this script gives the EXACT times: speech segments and the pauses between them (energy envelope, 10 ms).

  python3 align_voice.py VOICE.wav                          pauses + speech segments, writes VOICE_timing.json/.tsv
  python3 align_voice.py VOICE.wav --phrases "khane ke baad garam chai|india mein har ghar ki aadat|..."
                                                            fits your phrases (in order) onto the speech -> start/end each
  python3 align_voice.py VOICE.wav --snap 2.8,4.9,9.2       moves each rough beat time to the nearest pause (+-0.4 s)
Options: --min-pause 0.15 (s)   --tol 0.4 (s)   --thresh-db (auto)
WAV works everywhere; mp3 / m4a need ffmpeg or PyAV in the sandbox (else ask the user for a WAV).
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mm_audio  # noqa: E402

HOP = 0.01


def envelope(x):
    mono = x.mean(1)
    h = int(mm_audio.SR * HOP)
    n = len(mono) // h
    rms = np.sqrt((mono[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    k = 5                                          # 50 ms smoothing
    return np.convolve(db, np.ones(k) / k, mode="same")


def segments(db, thresh=None, min_pause=0.15, min_speech=0.08):
    floor, loud = np.percentile(db, 10), np.percentile(db, 95)
    if thresh is None:
        thresh = floor + max(6.0, 0.30 * (loud - floor))
    speech = db > thresh
    runs, cur, start = [], speech[0], 0
    for i in range(1, len(speech) + 1):
        if i == len(speech) or speech[i] != cur:
            runs.append([cur, start, i]); start = i
            if i < len(speech):
                cur = speech[i]
    # short pauses become speech, short blips become silence
    for r in runs:
        if not r[0] and (r[2] - r[1]) * HOP < min_pause and r[1] > 0 and r[2] < len(speech):
            r[0] = True
    merged = []
    for r in runs:
        if merged and merged[-1][0] == r[0]:
            merged[-1][2] = r[2]
        else:
            merged.append(list(r))
    segs = [(a * HOP, b * HOP) for s, a, b in merged if s and (b - a) * HOP >= min_speech]
    pauses = [(segs[i][1], segs[i + 1][0]) for i in range(len(segs) - 1)]
    return segs, pauses, thresh


def fit_phrases(segs, db, phrases):
    """Map K phrases (in order) onto the speech segments: merge across the shortest pauses, or split the longest
    segments at their quietest point, until there are K; then return [(phrase, start, end)]."""
    segs = [list(s) for s in segs]
    K = len(phrases)
    while len(segs) > K:
        gaps = [segs[i + 1][0] - segs[i][1] for i in range(len(segs) - 1)]
        i = int(np.argmin(gaps))
        segs[i][1] = segs[i + 1][1]
        del segs[i + 1]
    while len(segs) < K:
        i = int(np.argmax([b - a for a, b in segs]))
        a, b = segs[i]
        lo, hi = int((a + (b - a) * .25) / HOP), int((a + (b - a) * .75) / HOP)
        m = (lo + int(np.argmin(db[lo:hi]))) * HOP if hi > lo else (a + b) / 2
        segs[i:i + 1] = [[a, m], [m, b]]
    return [(p, a, b) for p, (a, b) in zip(phrases, segs)]


def snap(times, pauses, tol):
    out = []
    for t in times:
        best = None
        for a, b in pauses:
            for c in (a, (a + b) / 2, b):
                if abs(c - t) <= tol and (best is None or abs(c - t) < abs(best - t)):
                    best = c
        out.append((t, round(best, 2) if best is not None else t))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio")
    ap.add_argument("--phrases")
    ap.add_argument("--snap")
    ap.add_argument("--min-pause", type=float, default=0.15)
    ap.add_argument("--tol", type=float, default=0.4)
    ap.add_argument("--thresh-db", type=float)
    a = ap.parse_args()
    x = mm_audio.read_audio(a.audio)
    dur = len(x) / mm_audio.SR
    db = envelope(x)
    segs, pauses, th = segments(db, a.thresh_db, a.min_pause)
    print(f"{os.path.basename(a.audio)}: {dur:.2f}s, speech threshold {th:.1f} dB, {len(segs)} speech segments, "
          f"{len(pauses)} pauses")
    print("pauses (beat boundaries):")
    for p0, p1 in pauses:
        print(f"  {p0:6.2f} - {p1:6.2f}  ({p1 - p0:.2f}s)  cut at {(p0 + p1) / 2:.2f}")
    res = dict(duration=round(dur, 3), threshold_db=round(float(th), 1),
               speech=[[round(s, 2), round(e, 2)] for s, e in segs],
               pauses=[[round(s, 2), round(e, 2)] for s, e in pauses])
    if a.phrases:
        ph = [p.strip() for p in a.phrases.split("|") if p.strip()]
        fit = fit_phrases(segs, db, ph)
        print("phrases:")
        for p, s, e in fit:
            print(f"  {s:6.2f} - {e:6.2f}  {p}")
        res["phrases"] = [dict(text=p, start=round(s, 2), end=round(e, 2)) for p, s, e in fit]
    if a.snap:
        sn = snap([float(v) for v in a.snap.split(",")], pauses, a.tol)
        print("snapped beats:")
        for t, s in sn:
            print(f"  {t:6.2f} -> {s:6.2f}{'' if s != t else '  (no pause within tol, kept)'}")
        res["snapped"] = [[t, s] for t, s in sn]
    base = os.path.splitext(a.audio)[0]
    json.dump(res, open(base + "_timing.json", "w"), indent=1)
    with open(base + "_timing.tsv", "w") as f:
        f.write("kind\tstart\tend\ttext\n")
        for s, e in segs:
            f.write(f"speech\t{s:.2f}\t{e:.2f}\t\n")
        for s, e in pauses:
            f.write(f"pause\t{s:.2f}\t{e:.2f}\t\n")
        for p in res.get("phrases", []):
            f.write(f"phrase\t{p['start']:.2f}\t{p['end']:.2f}\t{p['text']}\n")
    print("wrote", base + "_timing.json", "and .tsv")


if __name__ == "__main__":
    main()

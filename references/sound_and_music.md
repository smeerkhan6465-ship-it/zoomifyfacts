# Sound and music

Everything here runs in pure Python (`scripts/mm_audio.py`), mixed automatically when `reel.py` renders.
No music is shipped (the V4 tracks were Epidemic Sound): use the code-made bed, the user's own two tracks, or none.

## Sound

- Voice 1.00, low ambient bed 0.12 (dark) / 0.10 (calm) ducked under the voice. SFX cues use the existing
  per-cue level followed by a global 0.75 gain, reducing every effect by 25% while leaving voice and music alone.
- An SFX on **every physical event**: `whoosh` on whips and tilts, `tick` / `click` on each landing coin or pot,
  `paper` on cards sliding in, `thud` on stamps, tiles and heavy drops, `pop` on pins and pop-ins, `riser` before
  a reveal, `ding_soft` on the fix / a tick drawing.
  `R.sfx("click", 3.40, 0.30, 0.4)` = name, time (s, sample-exact), requested volume, optional length, optional
  `media_start`. The mixer applies the 25% SFX reduction automatically; do not lower it a second time.
- The 8 sounds are made in code (`scripts/make_sfx.py` → `assets/sfx/*.wav`, free to share). The V4 cue names still
  work and map to them: `whoosh_soft`→whoosh, `swoosh_light`→paper, `whoosh_riser`/`riser_clean`→riser,
  `boom_low`/`boom_impact`→thud, `metal_click`→click, `ding_bell`→ding_soft. A file path works too (the user's own CC0 sound).
- **Mastering is automatic** when there is a voice: −14 LUFS integrated (ITU BS.1770 gating; matches ffmpeg's
  ebur128 meter) and a −1 dBFS look-ahead limiter. Without a voice, the same 25% reduction applies to SFX; voice/music mastering is not applicable.

### Music follows the story: dark under the problem, calm under the fix (user's rule, V4, 2026-11-23)
- **Problem part** (Pain → Poke, up to the line where the fix starts): a dark bed.
- **Switch on the first "fix" line** (V4: 0:29, "To chai chhodni nahi hai"): the dark bed fades out over ~1.4 s
  (starting 1.0 s before the switch) and the calm bed comes in hard at the switch, overlapping the tail.
- **Fix / payoff part:** a soft, cozy bed with a warm low-pass at 5500 Hz, **ducked under the voice**
  (sidechain-style, threshold −30 dB, ratio 4, attack 20 ms, release 300 ms), faded out over the last 1.5 s.
- One call does all of it:
  ```python
  R.music(dark="assets/audio/dark.mp3", calm="assets/audio/calm.mp3", switch=29.0, calm_start=8.42)
  R.music(procedural=True, switch=29.0)      # no tracks: a quiet code-made bed (minor drone + pulse -> major pad + ticks)
  ```
- **Start the calm track on its beat, not its intro.** Circle's first 8 s are a quiet intro (about −22 dB), so
  starting there made the switch inaudible (−48 dB). V4 starts it at 8.42 s (`calm_start`). Check any new track's
  first 10 s for an intro before choosing where to start it.
- **Check the levels per section** (`python3 scripts/mix_audio.py --loudness out/<name>.mp4` for the total):
  - dark bed about −36 dB under the voice;
  - calm bed −38 to −42 dB under the voice, rising to about −32 dB in pauses (the duck is working).
- mp3 / m4a music and voice need ffmpeg or PyAV in the sandbox to decode (`scripts/check_cloud_env.py` says);
  WAV always works.


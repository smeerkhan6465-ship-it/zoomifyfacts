# Reel progress

The AI keeps this file up to date. To pick up later (a new chat, another day), upload the reel folder (or its zip)
and say "continue my ZoomifyFacts reel".

## The answers (from the start questions)
- Topic:
- Had at start: topic only / script / voice-over
- Length:            Â· Language:
- Facts + sources:
- Can make images:   yes / no
- Music:             code-made bed / own tracks (uploaded) / none
- Ending line:
- Folder:

## Steps
- [ ] 0. Local environment / GPU check passed (`scripts/check_local_env.py`)
- [ ] 1. Script written / checked â†’ `SCRIPT.md` (user OK)
- [ ] 2. Voice-over uploaded â†’ `assets/audio/voiceover.wav` (or .m4a / .mp3 if ffmpeg/PyAV exist)
- [ ] 3. Phrase times â†’ `assets/audio/voiceover_timing.tsv` (listened + `scripts/align_voice.py`)
- [ ] 4. Beat sheet â†’ `BEAT_SHEET.md` (user OK)
- [ ] 5. Images: reused from the library + list of missing ones â†’ `IMAGES_NEEDED.md`
- [ ] 6. Missing generated images placed in `<project>/assets/images_in/`, plates prepared, props cut out and checked
- [ ] 7. Reel built â†’ `reel.py`
- [ ] 8. Music: `R.music(...)` set (or none), switch on the first fix line
- [ ] 9. Checks passed (`reel.py --check`, beat stills `--snap` looked at, mistakes list)
- [ ] 10. Stills / `--preview` video reviewed by the user, all notes fixed (user OK)
- [ ] 11. Final render, motion check PASS, loudness âˆ’14 LUFS (automatic) â†’ final file:
- [ ] 12. Good new images added to the skill's `assets/library/`

## Waiting on the user
- (what Claude needs next, in one line)

## Notes


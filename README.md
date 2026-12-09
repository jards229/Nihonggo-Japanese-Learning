# Nihonggo-Japanese-Learning
Language moat -- road to bilingualism

## Japanese Sound Lab
`index.html` is a single self-contained page. It plays Japanese with the device's ja-JP voice and never falls back to another language.

### Recorded audio pack
The page plays recorded clips when `audio/manifest.json` sits next to `index.html`. A clip is used when one exists for the text. Everything else uses the device voice. The voice dropdown switches between the two. The committed `audio/` folder was built with Open JTalk (below).

Build or rebuild it:
- `python3 tools/make_audio.py --engine openjtalk`
  - Needs `open_jtalk`, ffmpeg and Node.js. Debian/Ubuntu: `apt install open-jtalk open-jtalk-mecab-naist-jdic hts-voice-nitech-jp-atr503-m001`.
  - One plain male voice. Credit required (CC BY 3.0, Nagoya Institute of Technology). The page shows it.
- `python3 tools/make_audio.py --engine voicevox --list`, then `--engine voicevox --speaker <id>`
  - Needs [VOICEVOX](https://voicevox.hiroshiba.jp/) running on `http://127.0.0.1:50021`. Nicer character voices. Read each character's terms. The page shows the credit.
- Safe to re-run. Existing clips are skipped. `--force` rebuilds all. Re-run after changing words in `index.html`.

`tools/overrides.json` changes what the engine reads for a text, per engine. It reads は/へ/を as katakana so they are not read as particles. It gives 箸 and 橋 explicit pitch for VOICEVOX. For Open JTalk it lengthens おじいさん and おばあさん, because that voice shortens those long vowels.

Known limits of the Open JTalk clips:
- The voice is dated and robotic, but its dictionary gives 箸 a falling pitch and 橋 a rising pitch (measured).
- Extra-beat pairs (long vowel, small っ) are 17% to 36% longer than their short partner. A real speaker makes a larger gap.
- Nobody has listened to the clips yet. Check them by ear.

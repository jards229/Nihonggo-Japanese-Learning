# Nihonggo-Japanese-Learning
Language moat -- road to bilingualism

## Japanese Sound Lab
`index.html` is a single self-contained page. It plays Japanese with the device's ja-JP voice and never falls back to another language.

### Optional: recorded audio pack (free, VOICEVOX)
The page also plays recorded clips when `audio/manifest.json` sits next to `index.html`. A clip is used when one exists for the text. Everything else uses the device voice. The voice dropdown switches between the two.

1. Install and start [VOICEVOX](https://voicevox.hiroshiba.jp/) (engine on `http://127.0.0.1:50021`). Install `ffmpeg` and Node.js.
2. List voices: `python3 tools/make_audio.py --list`
3. Build clips: `python3 tools/make_audio.py --speaker <id>`
   - Writes `audio/manifest.json` and one clip per text (about 300 texts).
   - Safe to re-run. Existing clips are skipped. `--force` rebuilds all.
4. Listen to the clips, especially はし (箸/橋) and the lone は/へ/を.
5. Commit `audio/` and publish the page together with that folder.

Rules:
- The page shows the voice credit from the manifest ("VOICEVOX:<character>"). Read that character's own terms of use before sharing the page with anyone.
- `tools/overrides.json` changes what the engine reads for a text. It reads は/へ/を as katakana so they are not read as particles. It sets pitch for 箸 and 橋 with AquesTalk-style kana (`'` marks the pitch drop). Edit it if a clip sounds wrong.
- If you change the words in `index.html`, re-run step 3.

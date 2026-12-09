#!/usr/bin/env python3
"""Build the recorded-clip audio pack for Japanese Sound Lab with a local VOICEVOX engine.

Needs: Python 3.8+, node (to read the page data), a running VOICEVOX engine
(default http://127.0.0.1:50021), and ffmpeg (optional; without it clips stay WAV).
No pip packages.

  python3 tools/make_audio.py --list                 # show voices and their ids
  python3 tools/make_audio.py --speaker 2            # build audio/ next to index.html
  python3 tools/make_audio.py --speaker 2 --force    # rebuild every clip

Output: audio/manifest.json plus one clip per text. The page loads audio/manifest.json
and plays a clip when one exists for the text, otherwise it uses the device voice.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def call(host, method, path, params=None, body=None, raw=False):
    url = host.rstrip("/") + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = r.read()
    return payload if raw else json.loads(payload.decode("utf-8"))


def speakers(host):
    out = []
    for sp in call(host, "GET", "/speakers"):
        for st in sp.get("styles", []):
            out.append((st["id"], sp["name"], st["name"]))
    return out


def synth(host, speaker, text, is_kana):
    q = call(host, "POST", "/audio_query", {"text": text, "speaker": speaker, **({"is_kana": "true"} if is_kana else {})})
    q["prePhonemeLength"] = 0.1
    q["postPhonemeLength"] = 0.15
    q["speedScale"] = 1.0
    return call(host, "POST", "/synthesis", {"speaker": speaker}, body=q, raw=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="http://127.0.0.1:50021")
    ap.add_argument("--speaker", type=int, default=2, help="style id, see --list (default 2)")
    ap.add_argument("--out", default=os.path.join(ROOT, "audio"))
    ap.add_argument("--texts", help="JSON list of texts; default: read from index.html via node")
    ap.add_argument("--overrides", default=os.path.join(ROOT, "tools", "overrides.json"))
    ap.add_argument("--credit", help='credit line, default "VOICEVOX:<character name>"')
    ap.add_argument("--format", choices=["mp3", "wav"], help="default mp3 when ffmpeg exists, else wav")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    try:
        sp = speakers(a.host)
    except (urllib.error.URLError, OSError) as e:
        sys.exit("Cannot reach VOICEVOX at %s (%s). Start the VOICEVOX app or engine first." % (a.host, e))
    if a.list:
        for i, n, s in sp:
            print("%5d  %s (%s)" % (i, n, s))
        return
    names = {i: (n, s) for i, n, s in sp}
    if a.speaker not in names:
        sys.exit("Speaker id %d not found. Run with --list." % a.speaker)
    credit = a.credit or ("VOICEVOX:" + names[a.speaker][0])

    if a.texts:
        texts = json.load(open(a.texts, encoding="utf-8"))
    else:
        if not shutil.which("node"):
            sys.exit("node not found. Install Node.js or pass --texts texts.json (made by tools/extract_texts.js).")
        texts = json.loads(subprocess.check_output(["node", os.path.join(ROOT, "tools", "extract_texts.js"), os.path.join(ROOT, "index.html")]).decode("utf-8"))
    overrides = {}
    if a.overrides and os.path.exists(a.overrides):
        overrides = json.load(open(a.overrides, encoding="utf-8"))

    ffmpeg = shutil.which("ffmpeg")
    fmt = a.format or ("mp3" if ffmpeg else "wav")
    if fmt == "mp3" and not ffmpeg:
        sys.exit("ffmpeg not found. Install it or use --format wav.")
    os.makedirs(a.out, exist_ok=True)

    clips, failed = {}, []
    for n, text in enumerate(texts, 1):
        name = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10] + "." + fmt
        path = os.path.join(a.out, name)
        clips[text] = name
        if os.path.exists(path) and not a.force:
            continue
        ov = overrides.get(text, {})
        try:
            wav = synth(a.host, a.speaker, ov.get("text", text), bool(ov.get("kana")))
            if fmt == "wav":
                open(path, "wb").write(wav)
            else:
                subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-f", "wav", "-i", "pipe:0", "-ac", "1", "-ar", "24000", "-b:a", "48k", path], input=wav, check=True)
        except Exception as e:  # keep going, report at the end
            failed.append((text, str(e)))
            clips.pop(text, None)
            print("FAILED %r: %s" % (text, e), file=sys.stderr)
        if n % 25 == 0:
            print("%d/%d" % (n, len(texts)))

    manifest = {"version": 1, "engine": "VOICEVOX", "speaker": a.speaker, "credit": credit, "clips": clips}
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    size = sum(os.path.getsize(os.path.join(a.out, c)) for c in set(clips.values()))
    print("Done: %d clips, %.1f MB, credit %r. %d failed." % (len(clips), size / 1e6, credit, len(failed)))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

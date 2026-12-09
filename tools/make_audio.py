#!/usr/bin/env python3
"""Build the recorded-clip audio pack for Japanese Sound Lab.

Two engines:
  voicevox   a running VOICEVOX engine (default http://127.0.0.1:50021). Character voices.
  openjtalk  the open_jtalk command (Debian/Ubuntu: apt install open-jtalk
             open-jtalk-mecab-naist-jdic hts-voice-nitech-jp-atr503-m001). One plain
             male voice, CC BY 3.0 credit only.

Needs: Python 3.8+, node (to read the page data), ffmpeg (optional; without it clips stay WAV).
No pip packages.

  python3 tools/make_audio.py --engine voicevox --list     # show voices and their ids
  python3 tools/make_audio.py --engine voicevox --speaker 2
  python3 tools/make_audio.py --engine openjtalk
  python3 tools/make_audio.py --engine openjtalk --force   # rebuild every clip

Output: audio/manifest.json plus one clip per text. The page loads audio/manifest.json
and plays a clip when one exists for the text, otherwise it uses the device voice.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request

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


OJ_DIC = "/var/lib/mecab/dic/open-jtalk/naist-jdic"
OJ_VOICE = "/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice"
OJ_CREDIT = "Open JTalk, HTS voice NIT ATR503 M001 (c) Nagoya Institute of Technology, CC BY 3.0"
OJ_SHORT = "Open JTalk, NIT voice"


def synth_openjtalk(text, dic, voice):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "o.wav")
        subprocess.run(["open_jtalk", "-x", dic, "-m", voice, "-ow", out], input=text.encode("utf-8"),
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return open(out, "rb").read()


TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.04,areverse")


def finalize(ffmpeg, wav, path, fmt):
    """Trim leading and trailing silence, add a short lead-in, level the peak to -3 dB, encode."""
    trimmed = subprocess.run([ffmpeg, "-loglevel", "error", "-f", "wav", "-i", "pipe:0", "-af", TRIM + ",adelay=60", "-ac", "1", "-ar", "24000", "-f", "wav", "pipe:1"],
                             input=wav, check=True, stdout=subprocess.PIPE).stdout
    det = subprocess.run([ffmpeg, "-hide_banner", "-f", "wav", "-i", "pipe:0", "-af", "volumedetect", "-f", "null", "-"],
                         input=trimmed, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL).stderr.decode("utf-8", "ignore")
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", det)
    gain = max(0.0, min(24.0, -3.0 - float(m.group(1)))) if m else 0.0
    cmd = [ffmpeg, "-loglevel", "error", "-y", "-f", "wav", "-i", "pipe:0", "-af", "volume=%.1fdB" % gain, "-ac", "1", "-ar", "24000"]
    if fmt == "mp3":
        cmd += ["-b:a", "48k"]
    subprocess.run(cmd + [path], input=trimmed, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=["voicevox", "openjtalk"], default="voicevox")
    ap.add_argument("--dic", default=OJ_DIC, help="openjtalk dictionary dir")
    ap.add_argument("--htsvoice", default=OJ_VOICE, help="openjtalk .htsvoice file")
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

    if a.engine == "voicevox":
        try:
            sp = speakers(a.host)
        except (urllib.error.URLError, OSError) as e:
            sys.exit("Cannot reach VOICEVOX at %s (%s). Start the VOICEVOX app or engine first." % (a.host, e))
        if a.list:
            for i, n, s_ in sp:
                print("%5d  %s (%s)" % (i, n, s_))
            return
        names = {i: (n, s_) for i, n, s_ in sp}
        if a.speaker not in names:
            sys.exit("Speaker id %d not found. Run with --list." % a.speaker)
        credit = a.credit or ("VOICEVOX:" + names[a.speaker][0])
    else:
        if a.list:
            sys.exit("--list applies to the voicevox engine only.")
        if not shutil.which("open_jtalk"):
            sys.exit("open_jtalk not found. Debian/Ubuntu: apt install open-jtalk open-jtalk-mecab-naist-jdic hts-voice-nitech-jp-atr503-m001")
        for f in (a.dic, a.htsvoice):
            if not os.path.exists(f):
                sys.exit("Missing %s. Pass --dic and --htsvoice." % f)
        credit = a.credit or OJ_CREDIT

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
        if ov.get("engine") and ov["engine"] != a.engine:
            ov = {}
        try:
            if a.engine == "voicevox":
                wav = synth(a.host, a.speaker, ov.get("text", text), bool(ov.get("kana")))
            else:
                wav = synth_openjtalk(ov.get("text", text), a.dic, a.htsvoice)
            if ffmpeg:
                finalize(ffmpeg, wav, path, fmt)
            else:
                open(path, "wb").write(wav)
        except Exception as e:  # keep going, report at the end
            failed.append((text, str(e)))
            clips.pop(text, None)
            print("FAILED %r: %s" % (text, e), file=sys.stderr)
        if n % 25 == 0:
            print("%d/%d" % (n, len(texts)))

    manifest = {"version": 1, "engine": a.engine, "speaker": a.speaker if a.engine == "voicevox" else None, "credit": credit, "short": (a.credit or (OJ_SHORT if a.engine == "openjtalk" else credit)), "clips": clips}
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    size = sum(os.path.getsize(os.path.join(a.out, c)) for c in set(clips.values()))
    print("Done: %d clips, %.1f MB, credit %r. %d failed." % (len(clips), size / 1e6, credit, len(failed)))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

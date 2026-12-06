"""VOICEVOX narration for each reel (same voice as past posts: 四国めたん ノーマル, speed 1.15).

Usage: python3 narrate.py reel01 [reel02 ...]
Needs a VOICEVOX engine at http://127.0.0.1:50021.
Writes out/<name>.timing.json (scene time remap, so a scene is held until its line ends)
and out/<name>_voice.wav (narration + sound effects, no BGM).
"""
import io, json, os, re, sys, urllib.parse, urllib.request, wave
import numpy as np
import audio  # reuse the sound effects

ENGINE = "http://127.0.0.1:50021"
SPEAKER = int(os.environ.get("VOICEVOX_SPEAKER", "2"))  # 2 = 四国めたん（ノーマル）
SR = audio.SR
READ = {"AI": "エーアイ", "Excel": "エクセル", "OK": "オーケー", "PDF": "ピーディーエフ", "SNS": "エスエヌエス"}
PRE, POST, LAST_EXTRA, OUT_FADE = 0.12, 0.35, 0.7, 0.35


def tts(text):
    for k, v in READ.items():
        text = text.replace(k, v)
    q = urllib.parse.urlencode({"text": text, "speaker": SPEAKER})
    query = json.load(urllib.request.urlopen(urllib.request.Request(f"{ENGINE}/audio_query?{q}", method="POST")))
    query.update(speedScale=1.15, prePhonemeLength=0.05, postPhonemeLength=0.1, outputSamplingRate=SR, outputStereo=False)
    req = urllib.request.Request(f"{ENGINE}/synthesis?speaker={SPEAKER}", data=json.dumps(query).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with wave.open(io.BytesIO(urllib.request.urlopen(req).read())) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
    return x


def scenes(html):
    dur = float(re.search(r"window.DURATION = ([\d.]+)", html).group(1))
    out = []
    for m in re.finditer(r'<section class="scene"([^>]*)>', html):
        a = m.group(1)
        t0 = max(0.0, float(re.search(r'data-in="(-?[\d.]+)"', a).group(1)))
        mo = re.search(r'data-out="([\d.]+)"', a)
        say = re.search(r'data-say="([^"]*)"', a).group(1)
        out.append([t0, float(mo.group(1)) if mo else dur, say])
    return out, dur


def remap(t, segs):
    """original timeline time -> new timeline time (for sound effects)"""
    for s in segs:
        if s["o0"] <= t < s["o1"]:
            body = (s["o1"] - s["o0"]) - OUT_FADE
            d = t - s["o0"]
            return s["n0"] + d if d <= body else s["n1"] - (s["o1"] - t)
    return segs[-1]["n1"]


def build(name):
    html = open(f"{name}.html", encoding="utf-8").read()
    sc, dur = scenes(html)
    segs, voices, n = [], [], 0.0
    for i, (o0, o1, say) in enumerate(sc):
        v = tts(say)
        need = PRE + len(v) / SR + POST + (LAST_EXTRA if i == len(sc) - 1 else 0)
        d = max(o1 - o0, need)
        segs.append(dict(o0=o0, o1=o1, n0=n, n1=n + d, say=say, voice=round(len(v) / SR, 2)))
        voices.append((n + PRE, v))
        n += d
    total = n
    mix = np.zeros(int(total * SR) + SR)
    for at, v in voices:
        audio.add(mix, v * 0.95, at)
    sfx = np.zeros_like(mix)
    gen = {"click": audio.click, "pop": audio.pop, "tick": audio.tick, "whoosh": audio.whoosh}
    for kind, t in audio.events(html):
        if t >= 0:
            audio.add(sfx, gen[kind]() * 0.6, remap(t, segs))
    out = np.tanh((mix + sfx)[: int(total * SR)] * 1.1) * 0.9
    pcm = (np.stack([out, out], axis=1) * 32767).astype(np.int16)
    with wave.open(f"out/{name}_voice.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    json.dump(dict(duration=round(total, 3), segments=segs), open(f"out/{name}.timing.json", "w"), ensure_ascii=False, indent=1)
    print(name, f"{dur}s -> {total:.1f}s", [s["voice"] for s in segs])


if __name__ == "__main__":
    for nm in sys.argv[1:]:
        build(nm)

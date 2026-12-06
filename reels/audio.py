"""Original BGM + SFX synced to each reel's timeline (royalty-free, generated from scratch).

Usage: python3 audio.py reel01 [reel02 ...]  -> out/<name>.wav
Events are read from the HTML: typewriter spans (data-type) -> key clicks,
pop elements -> pop, rows/table rows -> tick, scene changes -> whoosh.
"""
import re, sys, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / d)
    return e


def note(freq, dur, vol=0.2, decay=0.6):
    n = int(dur * SR); t = np.arange(n) / SR
    # electric-piano-ish: fundamental + soft harmonics + slight detune
    w = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 3)
         + 0.12 * np.sin(2 * np.pi * 3.01 * freq * t) * np.exp(-t * 6))
    return vol * w * env(n, 0.008, decay)


def add(buf, sig, at):
    i = int(at * SR)
    if i >= len(buf): return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i]


def midi(m): return 440 * 2 ** ((m - 69) / 12)


def bgm(dur):
    out = np.zeros(int(dur * SR) + SR)
    bpm = 96; beat = 60 / bpm; bar = beat * 4
    # IV - iii - ii - I in C (Fmaj7, Em7, Dm7, Cmaj7)
    chords = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]
    bars = int(dur / bar) + 1
    for b in range(bars):
        ch = chords[b % 4]; t0 = b * bar
        for k, m in enumerate(ch):  # soft strum
            add(out, note(midi(m + 12), bar * 1.1, 0.045, 1.2), t0 + k * 0.012)
        add(out, note(midi(ch[0] - 12), bar, 0.10, 0.5), t0)               # bass
        add(out, note(midi(ch[0] - 12), beat * 2, 0.07, 0.3), t0 + beat * 2.5)
        for s in range(4):  # kick on 1,3 ; hat on offbeats
            if s % 2 == 0:
                n = int(0.18 * SR); t = np.arange(n) / SR
                f = 110 * np.exp(-t * 25) + 45
                add(out, 0.18 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.08), t0 + s * beat)
            hat = rng.standard_normal(int(0.04 * SR)); hat = np.diff(hat, prepend=0)
            add(out, 0.035 * hat * env(len(hat), 0.001, 0.012), t0 + s * beat + beat / 2)
        # little melody on every other bar
        if b % 2 == 1:
            for i, m in enumerate([ch[3] + 12, ch[2] + 12, ch[1] + 12]):
                add(out, note(midi(m + 12), beat, 0.03, 0.35), t0 + beat * (1 + i * 0.5))
    # fade in/out
    n = len(out); fade = np.ones(n)
    fi = int(0.3 * SR); fo = int(1.2 * SR); end = int(dur * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[end - fo:end] = np.linspace(1, 0, fo); fade[end:] = 0
    return out * fade


def click():
    n = int(0.025 * SR); x = rng.standard_normal(n); x = np.diff(x, prepend=0)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * rng.uniform(1800, 2600) * t)
    return (0.10 * x + 0.06 * body) * env(n, 0.0005, 0.006)


def pop():
    n = int(0.12 * SR); t = np.arange(n) / SR
    f = 500 + 900 * np.exp(-t * 40)
    return 0.22 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.04)


def tick():
    n = int(0.08 * SR); t = np.arange(n) / SR
    return 0.12 * np.sin(2 * np.pi * 1320 * t) * env(n, 0.001, 0.025) + 0.06 * np.sin(2 * np.pi * 1980 * t) * env(n, 0.001, 0.015)


def whoosh():
    n = int(0.35 * SR); x = rng.standard_normal(n)
    # crude band sweep: moving-average lowpass with growing window, swelling envelope
    y = np.convolve(x, np.ones(12) / 12, mode="same")
    e = np.sin(np.pi * np.arange(n) / n) ** 2
    return 0.10 * y * e


def events(html):
    ev = []
    for m in re.finditer(r'<section class="scene"[^>]*? data-in="([\d.]+)"', html):
        ev.append(("whoosh", float(m.group(1)) - 0.1))
    for m in re.finditer(r'data-type="([\d.]+),([\d.]+)">([^<]*)<', html):
        s, d, txt = float(m.group(1)), float(m.group(2)), m.group(3)
        n = len(txt)
        for i in range(n):
            if rng.random() < 0.85:
                ev.append(("click", s + d * i / n))
    for m in re.finditer(r'<(\w+)[^>]*data-in="([\d.]+)"[^>]*data-anim="(pop|left)"', html):
        ev.append(("pop" if m.group(3) == "pop" else "tick", float(m.group(2))))
    for m in re.finditer(r'class="hl" data-hl="([\d.]+)"', html):
        ev.append(("tick", float(m.group(1))))
    return ev


def build(name):
    html = open(f"{name}.html", encoding="utf-8").read()
    dur = float(re.search(r"window.DURATION = ([\d.]+)", html).group(1))
    mix = bgm(dur) * 0.9
    sfx = np.zeros_like(mix)
    gen = {"click": click, "pop": pop, "tick": tick, "whoosh": whoosh}
    for kind, t in events(html):
        if t >= 0:
            add(sfx, gen[kind](), t)
    out = (mix + sfx)[: int(dur * SR)]
    out = np.tanh(out * 1.2) * 0.8  # gentle limiter
    stereo = np.stack([out, out], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(f"out/{name}.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print("wav", name, dur)


if __name__ == "__main__":
    for n in sys.argv[1:]:
        build(n)

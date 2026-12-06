"""Lay the original BGM (audio.bgm) quietly under the narrated reels.

Usage: python3 mixbgm.py reel01 [reel02 ...]
Reads out/<name>_voice.mp4 (narration + SFX), writes out/<name>_bgm.mp4.
The video stream is copied as is; the BGM ducks a little while the narration speaks.
"""
import subprocess, sys
import numpy as np
import audio

SR = audio.SR
BGM_DB = -14.0   # BGM peak level (dBFS) between lines; about 10-15% of the narration loudness
DUCK_DB = -5.0   # extra cut while the voice is audible


def read_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def smooth(x, sec):
    n = max(1, int(sec * SR))
    return np.convolve(x, np.ones(n) / n, mode="same")


def build(name):
    src = f"out/{name}_voice.mp4"
    voice = read_audio(src)
    n = len(voice)
    music = audio.bgm(n / SR)[:n]
    music = music / (np.abs(music).max() + 1e-9)
    # voice envelope -> gain that dips while speaking (fast attack, slow release)
    level = smooth(np.abs(voice).mean(axis=1), 0.05)
    speaking = smooth((level > 0.02).astype(float), 0.25)
    gain = 10 ** ((BGM_DB + DUCK_DB * np.clip(speaking * 1.5, 0, 1)) / 20)
    mix = voice + (music * gain)[:, None]
    peak = np.abs(voice).max()
    if np.abs(mix).max() > peak:  # keep the narration's loudness; only tame overs
        over = np.abs(mix) > peak
        mix[over] = np.sign(mix[over]) * (peak + np.tanh((np.abs(mix[over]) - peak) * 4) * (0.99 - peak) / 1)
    print(name, "BGM rms dBFS (gaps / under voice):",
          *[round(20 * np.log10(np.sqrt(np.mean((music * 10 ** (d / 20)) ** 2))), 1) for d in (BGM_DB, BGM_DB + DUCK_DB)])
    pcm = (mix * 32767).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src,
                    "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", f"out/{name}_bgm.mp4"],
                   input=pcm, check=True)
    print(name, f"{n / SR:.1f}s -> out/{name}_bgm.mp4")


if __name__ == "__main__":
    for nm in sys.argv[1:] or ["reel01", "reel02", "reel03"]:
        build(nm)

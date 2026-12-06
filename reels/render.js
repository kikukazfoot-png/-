// Usage: node render.js [--voice] [reel01 reel02 ...]   (default: every reel*.html)
// --voice: use out/<name>.timing.json + out/<name>_voice.wav from narrate.py -> out/<name>_voice.mp4
// Renders each page frame by frame at 30fps into out/<name>.mp4 plus out/<name>_cover.jpg
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const FPS = 30;
const VOICE = process.argv.includes('--voice');
const args = process.argv.slice(2).filter((a) => a !== '--voice');
const OUT_FADE = 0.35;
// new-timeline time -> original timeline time: play the scene, hold its last frame while the line finishes, then play the exit
function toOrig(T, segs) {
  for (const s of segs) {
    if (T < s.n1) {
      const d = T - s.n0, body = (s.o1 - s.o0) - OUT_FADE, tail = s.n1 - T;
      if (d <= body) return s.o0 + d;
      if (tail <= OUT_FADE) return s.o1 - tail;
      return s.o0 + body;
    }
  }
  return segs[segs.length - 1].o1;
}
// subtitle = the sentence being spoken; a line is split at 。？ and timed by character count
function subtitleAt(T, segs) {
  for (const s of segs) {
    const v0 = s.n0 + 0.12, v1 = v0 + s.voice;
    if (T >= s.n0 && T < s.n1) {
      const parts = s.say.split(/(?<=[。？！])/).filter((p) => p.trim());
      const total = parts.reduce((a, p) => a + p.length, 0);
      let acc = v0;
      for (const p of parts) { acc += s.voice * p.length / total; if (T < acc) return p; }
      return T < v1 + 0.3 ? parts[parts.length - 1] : '';
    }
  }
  return '';
}
const names = args.length
  ? args
  : fs.readdirSync(__dirname).filter((f) => /^reel\d+\.html$/.test(f)).map((f) => f.replace('.html', ''));

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  fs.mkdirSync(path.join(__dirname, 'out'), { recursive: true });
  for (const name of names) {
    await page.goto('file://' + path.join(__dirname, name + '.html'));
    await page.evaluate(() => document.fonts.ready);await page.waitForTimeout(300);await page.evaluate(() => window.fixHeights());
    await page.waitForTimeout(500);
    let duration = await page.evaluate(() => window.DURATION);
    let map = (t) => t;
    let sub = () => null;
    let audioIn = ['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100'];
    let out = path.join(__dirname, 'out', name + '.mp4');
    if (VOICE) {
      const tm = JSON.parse(fs.readFileSync(path.join(__dirname, 'out', name + '.timing.json')));
      duration = tm.duration; map = (t) => toOrig(t, tm.segments);
      sub = (T) => subtitleAt(T, tm.segments);
      audioIn = ['-i', path.join(__dirname, 'out', name + '_voice.wav'), '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11'];
      out = path.join(__dirname, 'out', name + '_voice.mp4');
    }
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error',
      '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      ...audioIn,
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium',
      '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const total = Math.round(duration * FPS);
    for (let i = 0; i < total; i++) {
      await page.evaluate(([t, s]) => { window.render(t); if (s !== null) window.setSub(s); }, [map(i / FPS), sub(i / FPS)]);
      const buf = await page.screenshot({ type: 'jpeg', quality: 95 });
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    await new Promise((r) => ff.on('close', r));
    await page.evaluate(() => window.render(0));
    if (!VOICE) await page.screenshot({ path: path.join(__dirname, 'out', name + '_cover.jpg'), type: 'jpeg', quality: 95 });
    console.log('done', out, duration + 's');
  }
  await browser.close();
})();

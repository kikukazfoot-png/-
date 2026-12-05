// Usage: node render.js [reel01 reel02 ...]   (default: every reel*.html)
// Renders each page frame by frame at 30fps into out/<name>.mp4 plus out/<name>_cover.jpg
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const FPS = 30;
const names = process.argv.slice(2).length
  ? process.argv.slice(2)
  : fs.readdirSync(__dirname).filter((f) => /^reel\d+\.html$/.test(f)).map((f) => f.replace('.html', ''));

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  fs.mkdirSync(path.join(__dirname, 'out'), { recursive: true });
  for (const name of names) {
    await page.goto('file://' + path.join(__dirname, name + '.html'));
    await page.evaluate(() => document.fonts.ready);await page.waitForTimeout(300);await page.evaluate(() => window.fixHeights());
    await page.waitForTimeout(500);
    const duration = await page.evaluate(() => window.DURATION);
    const out = path.join(__dirname, 'out', name + '.mp4');
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error',
      '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
      '-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium',
      '-c:a', 'aac', '-shortest', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const total = Math.round(duration * FPS);
    for (let i = 0; i < total; i++) {
      await page.evaluate((t) => window.render(t), i / FPS);
      const buf = await page.screenshot({ type: 'jpeg', quality: 95 });
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    await new Promise((r) => ff.on('close', r));
    await page.evaluate(() => window.render(0));
    await page.screenshot({ path: path.join(__dirname, 'out', name + '_cover.jpg'), type: 'jpeg', quality: 95 });
    console.log('done', out, duration + 's');
  }
  await browser.close();
})();

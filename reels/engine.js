// Deterministic timeline: render(t) draws the frame at time t (seconds).
// data-in / data-out : appear / disappear time, data-anim : up | pop | left | fade | none
// data-type="start,dur" : typewriter for the element's text
// data-hl="time" (class .hl) : highlighter sweep
(function () {
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const easeOut = (x) => 1 - Math.pow(1 - x, 3);
  const easeBack = (x) => { const c = 1.7; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };

  const typed = [...document.querySelectorAll('[data-type]')];
  typed.forEach((el) => { el.dataset.full = el.textContent; });

  // Make every glyph present once so lazily loaded font subsets are fetched before rendering.
  const pre = document.createElement('div');
  pre.style.cssText = 'position:absolute;left:-9999px;top:0;font-weight:900';
  pre.textContent = typed.map((e) => e.dataset.full).join('') + document.body.innerText;
  document.body.appendChild(pre);
  const pre2 = pre.cloneNode(true); pre2.style.fontWeight = '400'; document.body.appendChild(pre2);
  const pre3 = pre.cloneNode(true); pre3.style.fontWeight = '700'; document.body.appendChild(pre3);

  window.render = function (t) {
    document.querySelectorAll('[data-in]').forEach((el) => {
      const tin = parseFloat(el.dataset.in);
      const tout = el.dataset.out ? parseFloat(el.dataset.out) : 1e9;
      const anim = el.dataset.anim || 'up';
      const p = clamp((t - tin) / 0.4);
      const q = clamp((t - tout) / 0.3);
      let tr = '';
      if (anim === 'up') tr = `translateY(${(1 - easeOut(p)) * 60}px)`;
      else if (anim === 'left') tr = `translateX(${(1 - easeOut(p)) * -80}px)`;
      else if (anim === 'pop') tr = `scale(${0.6 + 0.4 * easeBack(p)})`;
      const rot = el.dataset.rot ? ` rotate(${el.dataset.rot}deg)` : '';
      el.style.opacity = (anim === 'none' ? (t >= tin ? 1 : 0) : easeOut(p)) * (1 - q);
      el.style.transform = tr + rot;
      el.style.visibility = el.style.opacity > 0.001 ? 'visible' : 'hidden';
    });
    typed.forEach((el) => {
      const [s, d] = el.dataset.type.split(',').map(parseFloat);
      const full = el.dataset.full;
      const k = clamp((t - s) / d);
      const n = Math.round(full.length * k);
      const caret = k > 0 && k < 1 ? '<span class="caret">|</span>' : '';
      el.innerHTML = escape(full.slice(0, n)) + caret;
    });
    document.querySelectorAll('.hl[data-hl]').forEach((el) => {
      const k = easeOut(clamp((t - parseFloat(el.dataset.hl)) / 0.45));
      el.style.backgroundSize = `${k * 100}% 42%`;
    });
    const bar = document.querySelector('.progress i');
    if (bar) bar.style.width = `${clamp(t / window.DURATION) * 100}%`;
  };
  function escape(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\n/g, '<br>'); }
  // call after fonts load: reserve final height of typed text so centered layouts don't jump
  window.fixHeights = function () {
    typed.forEach((el) => { el.style.minHeight = ''; el.innerHTML = escape(el.dataset.full); el.style.minHeight = el.offsetHeight + 'px'; });
  };
  // subtitle for the narration line currently spoken (set by the renderer in voice mode)
  window.setSub = function (text) {
    let el = document.querySelector('.subtitle');
    if (!el) { el = document.createElement('div'); el.className = 'subtitle'; el.innerHTML = '<span></span>'; document.body.appendChild(el); }
    el.firstChild.textContent = text || '';
  };
  window.render(0);
})();

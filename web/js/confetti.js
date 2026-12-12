// Confete simples em canvas (sem bibliotecas), nas cores do Cantaê!.

const COLORS = ["#d85b3e", "#e8b94f", "#245b46", "#d9aea2", "#f5ebdd", "#7fd99b"];

export function confetti(canvas, { count = 160, durationMs = 3500 } = {}) {
  const ctx = canvas.getContext("2d");
  const w = (canvas.width = window.innerWidth);
  const h = (canvas.height = window.innerHeight);
  canvas.classList.add("on");
  const parts = Array.from({ length: count }, () => ({
    x: Math.random() * w,
    y: -20 - Math.random() * h * 0.5,
    vx: (Math.random() - 0.5) * 3,
    vy: 2 + Math.random() * 4,
    r: 4 + Math.random() * 6,
    a: Math.random() * Math.PI,
    va: (Math.random() - 0.5) * 0.3,
    c: COLORS[Math.floor(Math.random() * COLORS.length)],
  }));
  const t0 = performance.now();
  function frame(now) {
    ctx.clearRect(0, 0, w, h);
    for (const p of parts) {
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.04;
      p.a += p.va;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.a);
      ctx.fillStyle = p.c;
      ctx.fillRect(-p.r / 2, -p.r / 4, p.r, p.r / 2);
      ctx.restore();
    }
    if (now - t0 < durationMs) requestAnimationFrame(frame);
    else {
      ctx.clearRect(0, 0, w, h);
      canvas.classList.remove("on");
    }
  }
  requestAnimationFrame(frame);
}

/** Número que sobe até o valor final. */
export function countUp(el, to, durationMs = 1400) {
  const t0 = performance.now();
  return new Promise((resolve) => {
    function frame(now) {
      const k = Math.min(1, (now - t0) / durationMs);
      el.textContent = Math.round(to * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(frame);
      else resolve();
    }
    requestAnimationFrame(frame);
  });
}

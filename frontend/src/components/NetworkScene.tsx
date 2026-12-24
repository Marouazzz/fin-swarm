import { useEffect, useRef } from "react";

const NODES = 110;
const LINK = 0.52; // distance maximale entre deux points reliés
const PULSES = 14;

/** Points répartis régulièrement sur une sphère, avec quelques points à l'intérieur. */
const POINTS = Array.from({ length: NODES }, (_, i) => {
  const y = 1 - (2 * (i + 0.5)) / NODES;
  const angle = i * 2.399963;
  const r = Math.sqrt(1 - y * y);
  const depth = i % 5 === 0 ? 0.55 : 1;
  return { x: Math.cos(angle) * r * depth, y: y * depth, z: Math.sin(angle) * r * depth, alert: i % 17 === 3 };
});
const LINKS = POINTS.flatMap((a, i) =>
  POINTS.slice(i + 1).flatMap((b, k) => (Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) < LINK ? [[i, i + 1 + k] as const] : [])),
);

/**
 * Réseau 3D décoratif, dessiné sur un canvas sans librairie : la carte graphique reste libre pour Ollama.
 * Il s'arrête hors de l'écran, et reste fixe si l'utilisateur a demandé moins d'animations.
 */
export default function NetworkScene() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = 0;
    let height = 0;
    let frame = 0;
    let last = 0;
    let visible = true;
    let tilt = 0;
    let turn = 0;
    const pointer = { x: 0, y: 0 };

    const draw = (now: number) => {
      const radius = Math.min(width, height) * 0.43;
      turn += (pointer.x * 0.35 - turn) * 0.05;
      tilt += (pointer.y * 0.25 - tilt) * 0.05;
      const a = now / 9000 + turn;
      const b = 0.35 + tilt;
      const [ca, sa, cb, sb] = [Math.cos(a), Math.sin(a), Math.cos(b), Math.sin(b)];
      const p = POINTS.map((n) => {
        const x = n.x * ca - n.z * sa;
        const z = n.x * sa + n.z * ca;
        const y = n.y * cb - z * sb;
        const depth = n.y * sb + z * cb; // -1 derrière, 1 devant
        const scale = 1 / (1.35 - depth * 0.35);
        return { x: width / 2 + x * radius * scale, y: height / 2 + y * radius * scale, near: (depth + 1) / 2 };
      });

      ctx.clearRect(0, 0, width, height);
      ctx.lineWidth = 1;
      for (const [i, j] of LINKS) {
        const near = (p[i].near + p[j].near) / 2;
        const red = POINTS[i].alert || POINTS[j].alert;
        ctx.strokeStyle = red ? `rgba(230,36,41,${0.1 + near * 0.5})` : `rgba(11,95,255,${0.06 + near * 0.36})`;
        ctx.beginPath();
        ctx.moveTo(p[i].x, p[i].y);
        ctx.lineTo(p[j].x, p[j].y);
        ctx.stroke();
      }
      // Impulsions qui suivent les liens.
      for (let k = 0; k < PULSES; k++) {
        const t = now / 1800 + k / PULSES;
        const [i, j] = LINKS[(Math.floor(t) * 37 + k * 53) % LINKS.length];
        const f = t % 1;
        ctx.fillStyle = `rgba(7,40,120,${Math.sin(f * Math.PI) * (0.3 + p[i].near * 0.7)})`;
        ctx.beginPath();
        ctx.arc(p[i].x + (p[j].x - p[i].x) * f, p[i].y + (p[j].y - p[i].y) * f, 2, 0, 7);
        ctx.fill();
      }
      p.forEach((n, i) => {
        const size = 1.2 + n.near * 2.4;
        const color = POINTS[i].alert ? "230,36,41" : "11,95,255";
        ctx.fillStyle = `rgba(${color},${0.05 + n.near * 0.13})`;
        ctx.beginPath();
        ctx.arc(n.x, n.y, size * (POINTS[i].alert ? 5 : 3), 0, 7);
        ctx.fill();
        ctx.fillStyle = `rgba(${color},${0.3 + n.near * 0.7})`;
        ctx.beginPath();
        ctx.arc(n.x, n.y, POINTS[i].alert ? size * 1.5 : size, 0, 7);
        ctx.fill();
      });
    };

    const loop = (now: number) => {
      frame = 0;
      if (!visible) return;
      if (now - last > 32) {
        last = now;
        draw(now);
      }
      frame = requestAnimationFrame(loop);
    };
    const start = () => {
      if (still) draw(4000);
      else if (!frame) frame = requestAnimationFrame(loop);
    };

    const resize = new ResizeObserver(() => {
      const ratio = Math.min(window.devicePixelRatio, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      start();
    });
    resize.observe(canvas);
    const seen = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible) start();
    });
    seen.observe(canvas);
    const move = (e: PointerEvent) => {
      pointer.x = e.clientX / window.innerWidth - 0.5;
      pointer.y = e.clientY / window.innerHeight - 0.5;
    };
    window.addEventListener("pointermove", move);
    return () => {
      cancelAnimationFrame(frame);
      visible = false;
      resize.disconnect();
      seen.disconnect();
      window.removeEventListener("pointermove", move);
    };
  }, []);

  return <canvas ref={ref} className="hero__scene" aria-hidden="true" />;
}

import { useEffect, useRef, useState, type ReactNode } from "react";

const HEIGHT = 220;
const PAD = { left: 44, right: 14, top: 18, bottom: 26 };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const observer = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    observer.observe(ref.current!);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Arrondit le haut de l'axe à une valeur simple. */
function niceMax(value: number) {
  const step = 10 ** Math.floor(Math.log10(value || 1));
  return [1, 2, 4, 5, 10].map((m) => m * step).find((m) => m >= value) ?? value;
}

/** Une courbe, avec une bulle au survol ou au clavier. */
export function LineChart({ label, points, format, ends }: {
  label: string;
  points: Array<{ name: string; value: number; tip: ReactNode }>;
  format: (n: number) => string;
  ends: [string, string];
}) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);
  const max = niceMax(Math.max(...points.map((p) => p.value)));
  const band = Math.max(width - PAD.left - PAD.right, 1) / points.length;
  const x = (i: number) => PAD.left + band * (i + 0.5);
  const y = (v: number) => HEIGHT - PAD.bottom - (v / max) * (HEIGHT - PAD.top - PAD.bottom);
  const base = y(0);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i)} ${y(p.value)}`).join("");

  return (
    <div className="chart" ref={ref} onPointerLeave={() => setActive(null)}>
      {width > 0 && (
        <svg role="group" aria-label={label}>
          {[0, 0.5, 1].map((f) => (
            <g key={f}>
              <line className="chart__grid" x1={PAD.left} x2={width - PAD.right} y1={y(max * f)} y2={y(max * f)} />
              <text x={PAD.left - 8} y={y(max * f) + 4} textAnchor="end">
                {format(max * f)}
              </text>
            </g>
          ))}
          <path d={`${line}L${x(points.length - 1)} ${base}L${x(0)} ${base}Z`} fill="var(--red)" fillOpacity="0.08" />
          <path className="chart__line" d={line} stroke="var(--red)" pathLength={1} />
          {active !== null && <circle cx={x(active)} cy={y(points[active].value)} r="5" fill="var(--red)" stroke="var(--surface)" strokeWidth="2" />}
          <text x={PAD.left} y={HEIGHT - 8}>
            {ends[0]}
          </text>
          <text x={width - PAD.right} y={HEIGHT - 8} textAnchor="end">
            {ends[1]}
          </text>
          {points.map((p, i) => (
            <rect
              key={p.name}
              className="chart__hit"
              x={PAD.left + band * i}
              y={PAD.top}
              width={band}
              height={base - PAD.top}
              tabIndex={0}
              role="img"
              aria-label={`${p.name} : ${format(p.value)}`}
              onPointerEnter={() => setActive(i)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
            />
          ))}
        </svg>
      )}
      {active !== null && (
        <div className="tip" style={{ left: Math.min(Math.max(x(active), 90), Math.max(width - 90, 90)), top: y(points[active].value) - 12 }}>
          {points[active].tip}
        </div>
      )}
    </div>
  );
}

/** Barres horizontales, une par ligne. */
export function Bars({ rows, max, color }: { rows: Array<{ name: string; value: number; label: string; title?: string }>; max: number; color?: string }) {
  return (
    <ul className="bars">
      {rows.map((r) => (
        <li key={r.name} title={r.title}>
          <div className="bars__row">
            <span>{r.name}</span>
            <b>{r.label}</b>
          </div>
          <div className="bars__track">
            <div className="bars__fill" style={{ width: `${Math.min(100, (100 * r.value) / (max || 1))}%`, background: color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

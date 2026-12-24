/** Logo : un réseau en étoile dans un hexagone. */
export function Logo() {
  return (
    <svg width="36" height="36" viewBox="0 0 32 32" aria-hidden="true">
      <g fill="none" stroke="#e62429" strokeWidth="1.6" strokeLinejoin="round">
        <path d="M16 3l11.3 6.500v13L16 29 4.7 22.500v-13z" />
        <path d="M16 3v26M4.7 9.500l22.6 13M27.3 9.500l-22.6 13" strokeOpacity="0.7" />
        <path d="M16 9l6 3.500v7L16 23l-6-3.500v-7z" strokeOpacity="0.7" />
      </g>
      <circle cx="16" cy="16" r="4" fill="#0b5fff" stroke="#9cc0ff" />
    </svg>
  );
}

const ANGLES = Array.from({ length: 9 }, (_, i) => (Math.PI / 2) * (1 + i / 8));
const RINGS = [110, 200, 300, 410, 530, 660];
const at = (angle: number, r: number) => `${(760 + Math.cos(angle) * r).toFixed(1)} ${(Math.sin(angle) * r).toFixed(1)}`;

/** Toile géométrique discrète, dans le coin de toutes les pages. */
export function WebBackdrop() {
  return (
    <svg className="backdrop" viewBox="0 0 760 700" aria-hidden="true">
      {ANGLES.map((a) => (
        <path key={a} d={`M760 0L${at(a, 700)}`} />
      ))}
      {RINGS.map((r) => (
        <path
          key={r}
          d={ANGLES.slice(1).reduce((d, a, i) => `${d}Q${at((a + ANGLES[i]) / 2, r * 0.9)} ${at(a, r)}`, `M${at(ANGLES[0], r)}`)}
        />
      ))}
    </svg>
  );
}

const ICONS = {
  activity: "M3 12h4l3-8 4 16 3-8h4",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
  target: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z",
  check: "M4 12.500l5 5L20 6.5",
  alert: "M12 4l9 16H3zM12 10v4M12 17v.1",
  money: "M3 7h18v10H3zM12 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
  bell: "M6 9a6 6 0 1 1 12 0c0 6 2 7 2 7H4s2-1 2-7M10 20h4",
  user: "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c0-4 3.5-6 8-6s8 2 8 6",
};
export type IconName = keyof typeof ICONS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}

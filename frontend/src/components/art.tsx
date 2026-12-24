// Dessins originaux, inspirés d'une coccinelle et d'un chat noir.

/** Petit logo : une coccinelle vue du dessus. */
export function LadybugMark() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="#c8102e" />
      <path d="M4.2 7a15 15 0 0 1 23.6 0z" fill="#000" />
      <path d="M16 7v24" stroke="#000" strokeWidth="2" />
      {[[9.5, 14], [22.5, 14], [10, 23], [22, 23]].map(([x, y]) => (
        <circle key={`${x}-${y}`} cx={x} cy={y} r="2.8" fill="#000" />
      ))}
      <circle cx="16" cy="16" r="15" fill="none" stroke="#fff" strokeOpacity="0.35" />
    </svg>
  );
}

/** Image de l'accueil : un chat noir aux yeux verts devant des pois de coccinelle. */
export function HeroArt() {
  return (
    <svg className="hero__art" viewBox="0 0 560 360" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      <g fill="#121417">
        <circle cx="70" cy="70" r="34" />
        <circle cx="500" cy="54" r="62" />
        <circle cx="60" cy="262" r="50" />
        <circle cx="528" cy="226" r="36" />
        <circle cx="200" cy="26" r="20" />
      </g>
      {/* Chat */}
      <path d="M128 360c6-62 44-92 88-102h150c44 10 82 40 88 102z" fill="#1c2025" />
      <path
        d="M176 196c-6-46-4-96 10-134 4-9 12-9 18-2l46 50c26-7 56-7 82 0l46-50c6-7 14-7 18 2 14 38 16 88 10 134-6 62-56 96-115 96s-109-34-115-96z"
        fill="#121417"
      />
      <path d="M194 128c0-18 2-34 6-46l32 36c-16 4-28 6-38 10zM388 128c0-18-2-34-6-46l-32 36c16 4 28 6 38 10z" fill="#2b3037" />
      {/* Yeux */}
      <path d="M206 190c14-26 50-28 66 6-20 18-52 18-66-6z" fill="#4be37c" />
      <path d="M376 190c-14-26-50-28-66 6 20 18 52 18 66-6z" fill="#4be37c" />
      <ellipse cx="241" cy="190" rx="6" ry="16" fill="#0a0b0d" />
      <ellipse cx="341" cy="190" rx="6" ry="16" fill="#0a0b0d" />
      <circle cx="246" cy="183" r="3.5" fill="#fff" />
      <circle cx="346" cy="183" r="3.5" fill="#fff" />
      {/* Museau et moustaches */}
      <path d="M282 226h18l-9 10z" fill="#c8102e" />
      <path d="M291 236c0 14-18 16-24 6M291 236c0 14 18 16 24 6" fill="none" stroke="#6b737d" strokeWidth="3" strokeLinecap="round" />
      <path d="M214 232l-62-10M214 244l-60 8M368 232l62-10M368 244l60 8" stroke="#6b737d" strokeWidth="2.5" strokeLinecap="round" />
      {/* Collier et grelot */}
      <path d="M212 280c50 26 108 26 158 0l4 18c-54 28-112 28-166 0z" fill="#4be37c" />
      <circle cx="291" cy="316" r="17" fill="#e8b93a" />
      <path d="M275 313h32" stroke="#121417" strokeWidth="3" />
      <circle cx="291" cy="322" r="3.5" fill="#121417" />
    </svg>
  );
}

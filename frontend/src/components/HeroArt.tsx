/** Sheets of paper with a highlighter marking the sentence that answers the question. */
export function HeroArt() {
  const lines = [[64, 118], [64, 236], [64, 210], [64, 236], [64, 172], [64, 236], [64, 226], [64, 148]]
  return (
    <svg viewBox="0 0 440 340" className="w-full overflow-visible" aria-hidden="true">
      <g className="fill-sheet stroke-line" strokeWidth="1.5">
        <rect x="92" y="26" width="276" height="330" rx="4" transform="rotate(9 230 190)" />
        <rect x="66" y="22" width="276" height="330" rx="4" transform="rotate(-6 200 190)" />
        <rect x="40" y="14" width="284" height="336" rx="4" />
      </g>
      {lines.map(([x, width], i) => (
        <rect key={i} x={x} y={48 + i * 34} width={width} height={i === 0 ? 14 : 8} rx="2" className={i === 0 ? 'fill-ink' : 'fill-line'} />
      ))}
      <g className="animate-stroke" style={{ transformOrigin: '56px 0' }}>
        <path d="M56 174 L304 171 L306 195 L58 197 Z" className="fill-marker" />
        <rect x="64" y="180" width="172" height="8" rx="2" fill="#14151a" />
        <rect x="244" y="180" width="54" height="8" rx="2" fill="#14151a" />
      </g>
      <g className="animate-pen">
        <g transform="translate(66 186) rotate(-52)">
          <path d="M0 -9 L18 -13 L18 13 L0 5 Z" fill="#e0b800" />
          <path d="M18 -16 L44 -21 L44 21 L18 16 Z" className="fill-[light-dark(#14151a,#565a69)]" />
          <rect x="44" y="-23" width="128" height="46" rx="5" className="fill-marker" />
          <rect x="44" y="7" width="128" height="16" rx="5" fill="#e0b800" />
          <rect x="160" y="-23" width="22" height="46" rx="5" className="fill-[light-dark(#14151a,#565a69)]" />
        </g>
      </g>
    </svg>
  )
}

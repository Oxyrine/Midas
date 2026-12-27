import type { ReactNode } from "react";

// Where each letter hangs, left to right, and how far down the chain has dipped there.
const LETTERS: [string, number, number][] = [
  ["M", -76, 27],
  ["I", -37, 33],
  ["D", -3, 35],
  ["A", 37, 33],
  ["S", 75, 27],
];
const SWAGS = [0, 1, 2, 3, 4];

/** The name as a gold necklace, hung from the top of the page. */
function Necklace() {
  return (
    <svg className="necklace" viewBox="-160 0 320 88" role="img" aria-label="Midas">
      <path className="beads" d="M-152 -8C-132 12 -106 22 -76 27Q0 43 75 27C106 22 132 12 152 -8" />
      {LETTERS.map(([letter, x, y], i) => (
        <g key={letter} className="pendant" style={{ transformOrigin: `${x}px ${y}px`, animationDelay: `${i * 70}ms` }}>
          <circle cx={x} cy={y + 5} r="5.5" />
          <text x={x} y={y + 50}>
            {letter}
          </text>
        </g>
      ))}
    </svg>
  );
}

/** The rest of the chain, in loops out to both edges. It sits behind everything and says nothing. */
function Garland() {
  return (
    <svg className="garland" aria-hidden="true" focusable="false">
      <svg x="50%" overflow="visible">
        {[-1, 1].map((side) =>
          SWAGS.map((i) => {
            const from = side * (182 + i * 230);
            const middle = from + side * 115;
            return (
              <g key={side * (i + 1)}>
                <path className="beads" d={`M${from} -8Q${middle} 44 ${from + side * 230} -8`} />
                <path className="drop" d={`M${middle} 20C${middle + 9} 31 ${middle + 7} 40 ${middle} 40S${middle - 9} 31 ${middle} 20Z`} />
              </g>
            );
          }),
        )}
      </svg>
    </svg>
  );
}

export default function Header({ wide, children }: { wide: boolean; children: ReactNode }) {
  return (
    <header className={wide ? "top green wide" : "top green"}>
      {wide && <Garland />}
      {wide && (
        <nav className="links" aria-label="Main">
          <a href="#how">How it works</a>
          <a href="#letters">Letters</a>
          <a href="#questions">Questions</a>
        </nav>
      )}
      <Necklace />
      <div className="tools">{children}</div>
    </header>
  );
}

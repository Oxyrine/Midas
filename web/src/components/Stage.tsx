import { useEffect, useRef, type CSSProperties, type ReactNode } from "react";
import type { Load } from "../scale";
import { Jewel, KingHead, Weight } from "./King";

type Props = {
  load: Load;
  /** What stands on his arms, left and right of him. */
  title: readonly [string, string];
  className?: string;
  /** Under each pan. */
  left?: ReactNode;
  right?: ReactNode;
  /** What lies in each pan when it is not iron and gold. */
  words?: [string, string];
  /** The gold is off the scale. */
  off?: boolean;
  /** Along the floor, the full width of the page. */
  foot?: ReactNode;
  /** On his robe. */
  children: ReactNode;
};

const TILT = 5.5; // degrees when the beam hangs hardest

/** The whole first screen is Midas. His arms are the beam, they reach both edges, and his robe becomes the page. */
export default function Stage({ load, title, className = "", left, right, words, off = false, foot, children }: Props) {
  const { weights, gold } = load;
  const stage = useRef<HTMLElement>(null);
  useEffect(() => {
    // he watches the pointer
    const look = (e: PointerEvent) => {
      const eyes = stage.current?.querySelector(".eyes")?.getBoundingClientRect();
      if (!eyes || e.pointerType !== "mouse") return;
      const [x, y] = [e.clientX - eyes.x - eyes.width / 2, e.clientY - eyes.y];
      const far = Math.hypot(x, y) || 1;
      const reach = Math.min(1, far / 200);
      stage.current!.style.setProperty("--look", `${((5 * x) / far) * reach}px ${((2.5 * y) / far) * reach}px`);
    };
    addEventListener("pointermove", look, { passive: true });
    return () => removeEventListener("pointermove", look);
  }, []);

  const most = Math.max(1, ...weights.map((w) => w.amount));
  const wide = weights.length > 2 ? 0.66 : 0.92;
  const shrink = gold.length > 3 ? 0.6 : 1;
  const step = gold.length > 1 ? Math.min(66, (gold.length > 3 ? 150 : 112) / (gold.length - 1)) : 0;
  const lean = off ? load.apart : load.together;
  return (
    <section className={`hero green ${lean > 0.5 ? "worried" : "cheer"} ${off ? "off" : ""} ${className}`} style={{ "--tilt": `${-lean * TILT}deg` } as CSSProperties} ref={stage}>
      <h1 tabIndex={-1}>
        <span>{title[0]}</span> <span>{title[1]}</span>
      </h1>
      <div className="beam">
        <span className="arm" />
        <span className="arm" />
        <div className="hang">
          <svg className="midas" viewBox="-110 0 220 190" aria-hidden="true" focusable="false">
            <path className="string" d="M0 0L-86 146M0 0L86 146" />
            <g transform="translate(0 146)">
              {weights.map((w, i) => (
                <Weight key={w.loan} x={(i - (weights.length - 1) / 2) * (weights.length > 2 ? 58 : 78)} size={wide * Math.cbrt(w.amount / most)} />
              ))}
              {words && <text className="word" y="-14">{words[0]}</text>}
              <path className="cloth" d="M-98 0H98C84 44 -84 44 -98 0Z" />
            </g>
            <circle className="skin" r="15" />
          </svg>
          {left}
        </div>
        <div className="hang">
          <svg className="midas" viewBox="-110 0 220 190" aria-hidden="true" focusable="false">
            <path className="string" d="M0 0L-86 146M0 0L86 146" />
            <g transform="translate(0 146)">
              {gold.map((g, i) => (
                <g key={g.loan + g.name} transform={`translate(${(i - (gold.length - 1) / 2) * step} 2) scale(${shrink})`}>
                  <g className="lands" style={{ "--i": i } as CSSProperties}>
                    <Jewel name={g.name} />
                  </g>
                </g>
              ))}
              {words && <text className="word" y="-14">{words[1]}</text>}
              <path className="cloth-2" d="M-98 0H98C84 44 -84 44 -98 0Z" />
            </g>
            <circle className="skin-2" r="15" />
          </svg>
          {right}
        </div>
      </div>
      <div className="robe" aria-hidden="true" />
      <svg className="midas king-top" viewBox="220 0 200 290" aria-hidden="true" focusable="false">
        <KingHead />
      </svg>
      <div className="on-robe white">{children}</div>
      {foot}
    </section>
  );
}

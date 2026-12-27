import { useEffect, useRef, useState } from "react";
import type { Load } from "../scale";
import type { Scene } from "../scene";
import { rupees } from "../words";

/** The scale, with its amounts pinned under the pans. The 3D code arrives after the words, and a still picture stands in if it cannot run. */
export default function Scale({ load }: { load: Load }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const iron = useRef<HTMLUListElement>(null);
  const gold = useRef<HTMLUListElement>(null);
  const [state, setState] = useState<"loading" | "on" | "off">("loading");
  const key = JSON.stringify(load);

  useEffect(() => {
    let scene: Scene | undefined;
    let gone = false;
    /** Under its pan, but never off the edge of the screen. */
    const put = (el: HTMLElement | null, at: { x: number; y: number }) => {
      if (!el) return;
      const left = Math.min(Math.max(16, at.x - el.offsetWidth / 2), canvas.current!.clientWidth - el.offsetWidth - 16);
      el.style.transform = `translate(${left}px, ${at.y}px)`;
    };
    import("../scene")
      .then(({ createScene }) => {
        if (gone) return;
        scene = createScene(canvas.current!, load, {
          still: matchMedia("(prefers-reduced-motion: reduce)").matches,
          follow: (a, b) => {
            put(iron.current, a);
            put(gold.current, b);
          },
        });
        setState("on");
      })
      .catch(() => !gone && setState("off"));
    return () => {
      gone = true;
      scene?.dispose();
    };
  }, [key]);

  return (
    <div className={`scale ${state}`}>
      {state === "off" ? <img src="/scale.webp" alt="" /> : <canvas key={key} ref={canvas} aria-hidden="true" />}
      <ul ref={iron} className="pinned">
        {load.weights.map((w) => (
          <li key={w.loan}>
            Loan {w.loan} is short by <b>{rupees(w.amount)}</b>
          </li>
        ))}
      </ul>
      <ul ref={gold} className="pinned">
        {load.room.map((r) => (
          <li key={r.loan}>
            Loan {r.loan} has room for <b>{rupees(r.amount)}</b>
          </li>
        ))}
      </ul>
    </div>
  );
}

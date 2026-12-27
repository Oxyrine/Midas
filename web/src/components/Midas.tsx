import type { CSSProperties, ReactNode } from "react";
import type { View } from "../api";
import type { Load } from "../scale";
import { rupees } from "../words";

/* King Midas is the scale: a king in a robe whose arms are the beam. Flat shapes, one outline weight, dot eyes. */

export type Mood = "greet" | "listen" | "explain" | "cheer" | "worried";

/** From crown to hem. The mouth and brows are all drawn; the mood class shows the right ones. */
function King({ foot }: { foot: number }) {
  const w = 46 + (foot - 214) * 0.16; // the robe widens towards the floor
  return (
    <>
      <path className="robe" d={`M282 206C274 ${foot - 60} ${320 - w + 6} ${foot - 40} ${320 - w} ${foot}H${320 + w}C${320 + w - 6} ${foot - 40} 366 ${foot - 60} 358 206Z`} />
      <path className="hem" d={`M${320 - w + 5} ${foot - 15}H${320 + w - 5}`} />
      <rect className="head" x="265" y="110" width="110" height="116" rx="50" />
      <path className="crown" d="M283 122L274 68L301 92L320 56L339 92L366 68L357 122C335 113 305 113 283 122Z" />
      <g className="brows">
        <path d="M290 158L306 151M350 158L334 151" />
      </g>
      <g className="eyes">
        <circle className="white" cx="302" cy="176" r="12.5" />
        <circle className="white" cx="338" cy="176" r="12.5" />
        <g className="pupils">
          <circle cx="302" cy="177" r="5.5" />
          <circle cx="338" cy="177" r="5.5" />
        </g>
      </g>
      <path className="mouth smile" d="M305 202Q320 217 335 202" />
      <path className="mouth flat" d="M307 210Q320 201 333 210" />
      <circle className="mouth open" cx="320" cy="208" r="6.5" />
    </>
  );
}

const ARMS: Record<Mood, string> = {
  greet: "M264 232Q236 246 238 270M376 232Q412 220 408 178",
  listen: "M264 232Q236 246 238 270M376 232Q404 246 402 270",
  explain: "M264 232Q236 246 238 270M376 232Q402 244 418 226",
  cheer: "M264 232Q228 220 232 178M376 232Q412 220 408 178",
  worried: "M264 232Q236 246 238 270M376 232Q404 246 402 270",
};

/** Midas beside what he is saying. `needs` is the figure he ends on. */
export default function Midas({ mood, needs, children }: { mood: Mood; needs?: number; children: ReactNode }) {
  return (
    <div className="says">
      <svg className={`midas ${mood}`} viewBox="222 48 206 258" aria-hidden="true" focusable="false">
        <path className="edge" d={ARMS[mood]} />
        <King foot={300} />
      </svg>
      <div>
        <p>{children}</p>
        {needs !== undefined && (
          <p className="card">
            <Rupees n={needs} /> needed now
          </p>
        )}
      </div>
    </div>
  );
}

/** What Midas has to say during the calls. He only repeats figures the server sent. */
export function Guide({ view, judge }: { view: View; judge: boolean }) {
  if (view.fallback) return <Midas mood="worried">I didn't catch that. Press what you meant, or say it again.</Midas>;
  switch (view.phase) {
    case "lender":
      return (
        <Midas mood="listen">
          {judge
            ? `You're lender ${view.speaking_to} now. Say yes, no or name a fee, and watch the plan.`
            : `I'm on the line with lender ${view.speaking_to}. You answer for them.`}
        </Midas>
      );
    case "readback":
      return <Midas mood="explain">I repeat every amount before I use it.</Midas>;
    case "accept":
      return <Midas mood="explain">Meena, check this number. Nothing counts until you accept it.</Midas>;
    case "pause":
      return <Midas mood="explain">I'm telling Meena what changed, in Tamil. She decides.</Midas>;
    case "done":
      return (
        <Midas mood="cheer" needs={view.plan.cash_now}>
          Done.
        </Midas>
      );
    default:
      return null;
  }
}

/** An amount in the headline font. */
export const Rupees = ({ n }: { n: number }) => (
  <span className="rupees">
    <span>₹</span>
    {rupees(n).slice(1)}
  </span>
);

/* ---- the big scale ---- */

const ARM = 236; // the height of the beam
const PAN = 396; // where things rest
const LEFT = 100;
const RIGHT = 540;
const TILT = 11; // degrees when the beam hangs hardest

/** One loan's shortfall, as a cross weight. */
function Weight({ x, size }: { x: number; size: number }) {
  return (
    <g transform={`translate(${x} ${PAN}) scale(${size})`}>
      <rect className="iron" x="-15" y="-88" width="30" height="24" rx="8" />
      <path className="iron" d="M-28 -70H28L46 -35L28 0H-28L-46 -35Z" />
      <path className="iron-face" d="M-21 -50L-8 -44M21 -50L8 -44M-8 -17H8" />
      <circle className="iron-eye" cx="-13" cy="-34" r="4" />
      <circle className="iron-eye" cx="13" cy="-34" r="4" />
    </g>
  );
}

/** Drawn to rest on y = 0. Any other name is shown as a coin. */
function Jewel({ name }: { name: string }) {
  const n = name.toLowerCase();
  if (n.includes("bangle"))
    return (
      <>
        <circle className="g-out" cx="0" cy="-44" r="36" />
        <circle className="g-in" cx="0" cy="-44" r="36" />
        <circle className="g-beads" cx="0" cy="-44" r="36" pathLength="60" />
      </>
    );
  if (n.includes("necklace"))
    return (
      <>
        <path className="g-out" d="M-38 -84C-38 -34 -20 -26 0 -26S38 -34 38 -84" />
        <path className="g-in" d="M-38 -84C-38 -34 -20 -26 0 -26S38 -34 38 -84" />
        <circle className="gold-fill" cx="0" cy="-18" r="15" />
        <circle className="dot" cx="0" cy="-18" r="4.5" />
      </>
    );
  if (n.includes("chain"))
    return (
      <>
        {[-36, -12, 12, 36].map((x, i) => (
          <g key={x} transform={`translate(${x} ${i % 2 ? -26 : -18})`}>
            <ellipse className="g-out thin" rx="17" ry="11" />
            <ellipse className="g-in thin" rx="17" ry="11" />
          </g>
        ))}
      </>
    );
  if (n.includes("ring"))
    return (
      <>
        <circle className="g-out" cx="0" cy="-30" r="22" />
        <circle className="g-in" cx="0" cy="-30" r="22" />
        <path className="gem" d="M-14 -68L0 -80L14 -68L0 -50Z" />
      </>
    );
  return (
    <>
      <circle className="gold-fill" cx="0" cy="-34" r="32" />
      <circle className="ink-ring" cx="0" cy="-34" r="22" />
    </>
  );
}

function Side({ x, children }: { x: number; children: ReactNode }) {
  return (
    <g className="hang" style={{ transformOrigin: `${x}px ${ARM}px` }}>
      <path className="string" d={`M${x} ${ARM}L${x - 86} ${PAN}M${x} ${ARM}L${x + 86} ${PAN}`} />
      {children}
      <path className="pan" d={`M${x - 98} ${PAN}H${x + 98}C${x + 84} ${PAN + 44} ${x - 84} ${PAN + 44} ${x - 98} ${PAN}Z`} />
      <circle className="hand" cx={x} cy={ARM} r="14" />
    </g>
  );
}

/** The headline acted out: weights for what the loans lack, then the gold lands and the beam comes up. */
export function Scale({ load }: { load: Load }) {
  const { weights, gold, room, apart, together } = load;
  const most = Math.max(1, ...weights.map((w) => w.amount));
  const wide = weights.length > 2 ? 0.66 : 0.92;
  const shrink = gold.length > 6 ? 0.6 : gold.length > 3 ? 0.75 : 1;
  const step = gold.length > 1 ? Math.min(66, 112 / (gold.length - 1)) : 0;
  const lands = 0.7 + Math.max(0, gold.length - 1) * 0.16 + 0.42;
  const turn = { "--from": `${-apart * TILT}deg`, "--to": `${-together * TILT}deg`, "--lands": `${lands}s` } as CSSProperties;
  return (
    <figure className="scale" key={JSON.stringify(load)} style={turn}>
      <svg className={`midas big ${together > 0.5 ? "worried" : "relieved"}`} viewBox="0 48 640 440" aria-hidden="true" focusable="false">
        <g className="beam" style={{ transformOrigin: `320px ${ARM}px` }}>
          <path className="edge arm" d={`M${LEFT} ${ARM}H${RIGHT}`} />
          <path className="arm-fill" d={`M${LEFT} ${ARM}H${RIGHT}`} />
          <Side x={LEFT}>
            {weights.map((w, i) => (
              <Weight key={w.loan} x={LEFT + (i - (weights.length - 1) / 2) * (weights.length > 2 ? 58 : 78)} size={wide * Math.cbrt(w.amount / most)} />
            ))}
          </Side>
          <Side x={RIGHT}>
            {gold.map((g, i) => (
              <g key={g.loan + g.name} transform={`translate(${RIGHT + (i - (gold.length - 1) / 2) * step} ${PAN + 2}) scale(${shrink})`}>
                <g className="falls" style={{ animationDelay: `${0.7 + i * 0.16}s` }}>
                  <Jewel name={g.name} />
                </g>
              </g>
            ))}
          </Side>
        </g>
        <King foot={482} />
        <path className="rupee" d="M301 292H339M301 309H339M301 292H312C336 292 336 326 312 326H302L331 358" />
      </svg>
      <figcaption>
        <ul>
          {weights.map((w) => (
            <li key={w.loan}>
              Loan {w.loan} is short by <b>{rupees(w.amount)}</b>
            </li>
          ))}
        </ul>
        <ul>
          {room.map((r) => (
            <li key={r.loan}>
              Loan {r.loan} has room for <b>{rupees(r.amount)}</b>
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}

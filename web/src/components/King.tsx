import type { ReactNode } from "react";

/* King Midas, drawn like the king on a playing card: flat shapes, light on his right side and shade on his left. His
   moustache tells how things stand: it lifts when the gold is enough and droops when it is not. */

/** From crown to necklace. x = 320 is his middle, and y = 262 is the height of his arms. */
export function KingHead() {
  return (
    <g className="king">
      <path className="skin" d="M304 214H320V252H304Z" />
      <path className="skin-2" d="M320 214H336V252H320ZM304 226Q320 246 336 228V238Q320 252 304 238Z" />
      <circle className="skin" cx="268" cy="176" r="10" />
      <circle className="skin-2" cx="372" cy="176" r="10" />
      <path className="cloth collar" d="M320 238C292 240 268 246 258 264V290H320Z" />
      <path className="cloth-2 collar" d="M320 238C348 240 372 246 382 264V290H320Z" />
      <path className="trim" d="M290 243C294 278 346 278 350 243L337 240C332 258 308 258 303 240Z" />
      <path className="gem" d="M320 260L330 272L320 287L310 272Z" />
      <circle className="cloth" cx="266" cy="194" r="6.5" />
      <circle className="cloth-2" cx="374" cy="194" r="6.5" />
      <path className="skin" d="M270 122H321V238C295 238 270 216 270 178Z" />
      <path className="skin-2" d="M320 122H370V178C370 216 346 238 320 238Z" />
      <path className="skin" d="M319 148L335 194H319Z" />
      <g className="eyes">
        <path className="ball" d="M283 170Q297 157 311 170Q297 180 283 170ZM329 170Q343 157 357 170Q343 180 329 170Z" />
        <g className="pupils">
          <circle cx="297" cy="169" r="6" />
          <circle cx="343" cy="169" r="6" />
        </g>
        <path className="lid" d="M282 170Q297 156 312 170M328 170Q343 156 358 170" />
      </g>
      <path className="brow l" d="M281 150Q295 140 311 147" />
      <path className="brow r" d="M329 147Q345 140 359 150" />
      <path className="mouth smile" d="M308 219Q320 228 332 219" />
      <path className="mouth flat" d="M311 223H329" />
      <ellipse className="mouth open" cx="320" cy="222" rx="8" ry="6" />
      <path className="tash l" d="M321 200C308 193 296 199 286 205C275 211 262 208 262 194C250 208 260 226 280 223C299 221 313 215 321 210Z" />
      <path className="tash r" d="M319 200C332 193 344 199 354 205C365 211 378 208 378 194C390 208 380 226 360 223C341 221 327 215 319 210Z" />
      <path className="cloth" d="M276 112C258 96 252 78 254 58C276 66 292 82 298 112ZM321 24C300 50 288 78 292 112H321Z" />
      <path className="cloth-2" d="M364 112C382 96 388 78 386 58C364 66 348 82 342 112ZM320 24C340 50 352 78 348 112H320Z" />
      <path className="trim" d="M320 62L331 84L320 102L309 84ZM264 108H376V126Q320 134 264 126Z" />
      <path className="beads" d="M276 118Q320 125 366 118" />
      <circle className="trim" cx="254" cy="55" r="6" />
      <circle className="trim" cx="386" cy="55" r="6" />
      <circle className="trim" cx="320" cy="20" r="8" />
    </g>
  );
}

export type Mood = "greet" | "listen" | "explain" | "cheer" | "worried";

/** Head and shoulders, for beside his words. */
export const Bust = ({ mood }: { mood: Mood }) => (
  <svg className={`midas bust ${mood}`} viewBox="234 10 172 290" aria-hidden="true" focusable="false">
    <path className="cloth" d="M236 300C236 262 262 246 298 242H321V300Z" />
    <path className="cloth-2" d="M404 300C404 262 378 246 342 242H320V300Z" />
    <KingHead />
  </svg>
);

/** One loan's shortfall, as an iron shop weight. It rests on y = 0. */
export function Weight({ x, size }: { x: number; size: number }) {
  return (
    <g transform={`translate(${x} 0) scale(${size})`}>
      <path className="iron" d="M-13 -88H13V-62H-13ZM-28 -70H28L46 -35L28 0H-28L-46 -35Z" />
      <path className="iron-2" d="M0 -70H28L46 -35L28 0H0Z" />
    </g>
  );
}

const Ring = ({ children }: { children: (className: string) => ReactNode }) => (
  <>
    {children("g-out")}
    {children("g-in")}
  </>
);

/** Drawn to rest on y = 0. Any other name is shown as a coin. */
export function Jewel({ name }: { name: string }) {
  const n = name.toLowerCase();
  if (n.includes("bangle"))
    return (
      <>
        <Ring>{(c) => <circle className={c} cx="0" cy="-44" r="36" />}</Ring>
        <circle className="g-beads" cx="0" cy="-44" r="36" pathLength="60" />
      </>
    );
  if (n.includes("necklace"))
    return (
      <>
        <Ring>{(c) => <path className={c} d="M-38 -84C-38 -34 -20 -26 0 -26S38 -34 38 -84" />}</Ring>
        <circle className="trim" cx="0" cy="-18" r="15" />
        <circle className="gem" cx="0" cy="-18" r="5" />
      </>
    );
  if (n.includes("chain"))
    return (
      <>
        {[-36, -12, 12, 36].map((x, i) => (
          <g key={x} className="thin" transform={`translate(${x} ${i % 2 ? -26 : -18})`}>
            <Ring>{(c) => <ellipse className={c} rx="17" ry="11" />}</Ring>
          </g>
        ))}
      </>
    );
  if (n.includes("ring"))
    return (
      <>
        <Ring>{(c) => <circle className={c} cx="0" cy="-30" r="22" />}</Ring>
        <path className="cloth" d="M-14 -68L0 -80L14 -68L0 -50Z" />
      </>
    );
  return (
    <>
      <circle className="trim" cx="0" cy="-34" r="32" />
      <circle className="ink-ring" cx="0" cy="-34" r="22" />
    </>
  );
}

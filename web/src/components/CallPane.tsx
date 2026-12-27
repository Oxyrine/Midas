import { useEffect, useRef, useState } from "react";
import type { Send } from "../App";
import type { Line, View } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import { langOf } from "../words";
import Dock, { type Way } from "./Dock";
import { Guide } from "./Midas";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void };

const person = (who: string) => (who === "meena" ? "Meena" : `Lender ${who}`);
const speaker = (line: Line) => (line.who === "midas" ? `Midas to ${line.to === "meena" ? "Meena" : `lender ${line.to}`}` : person(line.who));

export default function CallPane({ view, judge, busy, send, mic, play, playLender }: Props) {
  const list = useRef<HTMLOListElement>(null);
  const [whole, setWhole] = useState(false); // the whole conversation, or only the question to answer now
  const [way, setWay] = useState<Way>("pick");
  const forMeena = view.speaking_to === "meena";

  useEffect(() => {
    // the newest line from its first word, however little room there is, and still there when the room or the text changes size
    const log = list.current!;
    const lines = [...log.querySelectorAll<HTMLElement>("li:not(.hidden)")];
    const show = () => log.scrollTo({ top: (lines.at(-1)?.offsetTop ?? 0) - 4 });
    show();
    const sizes = new ResizeObserver(show);
    [log, ...lines].forEach((el) => sizes.observe(el));
    return () => sizes.disconnect();
  }, [view.log.length, view.phase, whole]);

  // The dock shows these words large, so here they are only for screen readers, which this list tells about new lines.
  const below = view.phase === "pause" || view.phase === "done" ? view.say.map((s) => s.text) : [];
  const newest = view.log.length - 1;
  const asking = view.phase === "lender" || view.phase === "readback";
  const question = asking ? view.log.map((line) => line.who).lastIndexOf("midas") : newest; // still the question after a reply Midas missed
  const folded = (i: number) => !whole && !(asking && i >= question);
  const heading = view.phase === "done" ? "The calls are finished" : forMeena ? "Lender on hold while Meena decides" : `On the line: lender ${view.speaking_to}`;
  return (
    <section className={forMeena ? "call bright" : "call green"} aria-labelledby="call-title">
      <header className="call-head">
        <h2 id="call-title">{heading}</h2>
        <Guide view={view} judge={judge} />
      </header>
      <button type="button" className="plain earlier" aria-expanded={whole} onClick={() => setWhole(!whole)}>
        {whole ? "Hide conversation" : "Show conversation"}
      </button>
      <ol className={whole ? "log whole" : "log"} ref={list} role="log" aria-label="What was said" tabIndex={whole ? 0 : undefined}>
        {view.log.map((line, i) => (
          <li key={i} className={folded(i) || (i > newest - below.length && below.includes(line.text)) ? "hidden" : `${line.who === "midas" ? "midas" : "person"}${i === question ? " newest" : ""}`}>
            <span className="who">{speaker(line)}</span>
            <p lang={langOf(line)}>{line.text}</p>
            {line.meaning && <p className="meaning">{line.meaning}</p>}
          </li>
        ))}
      </ol>
      <Dock
        key={`${view.phase}-${view.speaking_to}-${view.asking}-${view.waiting[0]?.id}`}
        view={view}
        judge={judge}
        busy={busy}
        send={send}
        mic={mic}
        play={play}
        playLender={playLender}
        usual={way}
        setUsual={setWay}
      />
      {view.phase === "lender" && view.why && <p className="why">{view.why}</p>}
    </section>
  );
}

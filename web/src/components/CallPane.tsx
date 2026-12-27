import { useEffect, useRef } from "react";
import type { Send } from "../App";
import type { Line, View } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import { langOf } from "../words";
import Dock from "./Dock";
import { Guide } from "./Parrot";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void };

const person = (who: string) => (who === "meena" ? "Meena" : `Lender ${who}`);
const speaker = (line: Line) => (line.who === "midas" ? `Midas to ${line.to === "meena" ? "Meena" : `lender ${line.to}`}` : person(line.who));

export default function CallPane({ view, judge, busy, send, mic, play, playLender }: Props) {
  const list = useRef<HTMLOListElement>(null);
  const forMeena = view.speaking_to === "meena";

  useEffect(() => {
    // the newest line from its first word, however little room there is
    const newest = [...(list.current?.querySelectorAll<HTMLElement>("li:not(.hidden)") ?? [])].at(-1);
    if (newest) list.current!.scrollTo({ top: newest.offsetTop - 4 });
  }, [view.log.length, view.phase]);

  // The dock shows these words large, so here they are only for screen readers, which this list tells about new lines.
  const below = view.phase === "pause" || view.phase === "done" ? view.say.map((s) => s.text) : [];
  const newest = view.log.length - 1;
  const heading = view.phase === "done" ? "The calls are finished" : forMeena ? "Lender on hold while Meena decides" : `On the line: lender ${view.speaking_to}`;
  return (
    <section className={forMeena ? "call indigo" : "call celadon"} aria-labelledby="call-title">
      <header className="call-head">
        <h2 id="call-title">{heading}</h2>
        <Guide view={view} judge={judge} />
      </header>
      <ol className="log" ref={list} role="log" aria-label="What was said" tabIndex={0}>
        {view.log.map((line, i) => (
          <li key={i} className={i > newest - below.length && below.includes(line.text) ? "hidden" : `${line.who === "midas" ? "midas" : "person"}${i === newest ? " newest" : ""}`}>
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
      />
    </section>
  );
}

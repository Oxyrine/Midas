import { useEffect, useRef } from "react";
import type { Send } from "../App";
import type { Line, View } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import { langOf } from "../words";
import Dock from "./Dock";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void };

const person = (who: string) => (who === "meena" ? "Meena" : `Lender ${who}`);
const speaker = (line: Line) => (line.who === "midas" ? `Midas to ${line.to === "meena" ? "Meena" : `lender ${line.to}`}` : person(line.who));

export default function CallPane({ view, judge, busy, send, mic, play, playLender }: Props) {
  const list = useRef<HTMLOListElement>(null);
  const forMeena = view.speaking_to === "meena";

  useEffect(() => {
    list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [view.log.length, view.phase]);

  const onHold = view.phase === "pause" || view.phase === "accept";
  const done = view.phase === "done";
  const dotState = done ? "done" : onHold ? "hold" : "live";
  const stateLabel = done ? "Completed" : onHold ? "Paused for Meena" : "Live call";
  return (
    <section className={onHold ? "call on-hold" : "call"} aria-labelledby="call-title">
      <div className="call-head">
        <span className={`call-dot is-${dotState}`} aria-hidden="true" />
        <h2 id="call-title">
          {done ? "The calls are finished" : onHold ? "Lender on hold" : `On the line: lender ${view.speaking_to}`}
        </h2>
        <span className="call-state">{stateLabel}</span>
      </div>
      <ol className="log" ref={list} role="log" aria-label="What was said" tabIndex={0}>
        {view.log.map((line, i) => (
          <li key={i} className={line.who === "midas" ? "midas" : "person"}>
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
        forMeena={forMeena}
      />
    </section>
  );
}

import { useEffect, useRef, useState } from "react";
import type { Send } from "../App";
import type { Line, View } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import { screenOf } from "../screen";
import { capital, htmlLang, langOf, loansText } from "../words";
import { VolumeIcon } from "./Icons";
import Dock, { type Way } from "./Dock";
import { Bust } from "./King";
import type { Asked } from "./WhatIf";
import { moodOf, role } from "./Midas";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void; whatIf: (asked: Asked) => void };

const person = (view: View, who: string) => (who !== "meena" ? loansText(view, [who], "lender") : view.own ? "you" : "Meena");
const speaker = (view: View, line: Line) => (line.who === "midas" ? `Midas to ${person(view, line.to!)}` : capital(person(view, line.who)));

const asked = (view: View) => view.phase !== "start" && view.phase !== "done";

export default function CallPane({ view, judge, busy, send, mic, play, playLender, whatIf }: Props) {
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

  const pane = useRef<HTMLElement>(null);
  useEffect(() => {
    // on a phone this is one long page: each new step starts at its title, just under the cash that stays at the top
    const cash = document.querySelector(".cash-now");
    if (cash && getComputedStyle(cash).position === "sticky") scrollTo(0, pane.current!.getBoundingClientRect().top + scrollY - cash.clientHeight);
  }, [view.phase, view.speaking_to, view.asking]);

  useEffect(() => {
    if (whole) list.current!.scrollIntoView({ block: "center" }); // it opens above the button
  }, [whole]);

  // The dock shows these words large, so here they are only for screen readers, which this list tells about new lines.
  const below = view.phase === "pause" || view.phase === "done" ? view.say.map((s) => s.text) : [];
  const newest = view.log.length - 1;
  const asking = view.phase === "lender" || view.phase === "readback";
  const question = asking ? view.log.map((line) => line.who).lastIndexOf("midas") : newest; // still the question after a reply Midas missed
  // Midas answered something else first: show what was said to him, his reply, then the question
  const from = view.log[question - 1]?.aside ? question - (view.log[question - 2]?.who === "midas" ? 1 : 2) : question;
  const folded = (i: number) => !whole && !(asking && i >= from);
  const [title, hint] = role(view, judge);
  const t = screenOf(view);
  const lang = view.own && asked(view) ? htmlLang(view.language) : undefined; // the finished plan is in English
  return (
    <section ref={pane} className={forMeena ? "call bright" : "call green"} aria-labelledby="call-title">
      <header className="call-head" lang={lang}>
        <h1 id="call-title" tabIndex={-1}>{title}</h1>
        <p>{hint}</p>
      </header>
      <div className={whole ? "heard-so-far" : view.own ? "says asks mine" : "says asks"} role="log" aria-label="What was said">
        {!whole && asking && <Bust mood={moodOf(view)} />}
        <ol className={whole ? "log whole" : "log"} ref={list} tabIndex={whole ? 0 : undefined}>
          {view.log.map((line, i) => (
            <li key={i} className={folded(i) || (i > newest - below.length && below.includes(line.text)) ? "hidden" : `${line.who === "midas" ? "midas" : "person"}${i === question ? " newest" : line.aside ? " aside" : ""}`}>
              <span className="who">{speaker(view, line)}</span>
              <p lang={langOf(line)}>{line.text}</p>
              {line.yours && <p className="meaning" lang={langOf({ text: line.yours, language: view.language })}>{line.yours}</p>}
              {line.meaning && line.meaning !== line.text && <p className="meaning">{line.meaning}</p>}
            </li>
          ))}
        </ol>
      </div>
      {view.own && asking && !whole && view.say.every((line) => line.audio) && (
        <div className="row aloud" lang={lang}>
          <button type="button" className="icon-btn" onClick={() => play(view.say.map((line) => line.audio), true)}>
            <VolumeIcon />
            <span>{t.play}</span>
          </button>
          {view.say.length > 1 && <span className="small">{t.says_ai}</span>}
        </div>
      )}
      <Dock
        key={`${view.phase}-${view.speaking_to}-${view.asking}-${view.waiting[0]?.id}`}
        view={view}
        judge={judge}
        busy={busy}
        send={send}
        mic={mic}
        play={play}
        playLender={playLender}
        whatIf={whatIf}
        usual={way}
        setUsual={setWay}
      />
      <div className="more" lang={lang}>
        {(whole || view.log.some((line) => line.who !== "midas")) && (
          <button type="button" className="plain" aria-expanded={whole} onClick={() => setWhole(!whole)}>
            {whole ? t.hide_log : t.show_log}
          </button>
        )}
        {view.own && asking && (
          <button type="button" className="plain" disabled={busy} onClick={() => send("/go", { yes: false })}>
            {t.later}
          </button>
        )}
        {view.phase === "lender" && view.why && (
          <details>
            <summary>{t.why}</summary>
            <p lang="en">{view.why}</p>
          </details>
        )}
      </div>
    </section>
  );
}

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import lines from "../../../data/lines.json";
import type { Send } from "../App";
import type { Label, View, Waiting } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import { Rupees } from "./Midas";
import { amountText, ANSWER, isRupees, langOf, NUMBER, QUESTION } from "../words";
import { VolumeIcon } from "./Icons";
import Talk from "./Talk";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void };

/** Everything a person can do right now, in the colour of the call pane around it. */
export default function Dock({ view, judge, busy, send, mic, play, playLender }: Props) {
  const talk = (to: string) => <Talk {...{ voice: view.voice, mic, busy, to }} />;
  const say = (text: string) => send("/text", { text });
  const dock = useRef<HTMLDivElement>(null);
  // The controls just used are gone, so carry on from the new ones instead of the top of the page.
  useEffect(() => {
    if (document.activeElement === document.body) dock.current?.focus({ preventScroll: true });
  }, []);
  // What went wrong is said at the top. When typing is the way out, the text box has already taken the focus.
  useEffect(() => {
    if (view.fallback !== "type") dock.current?.scrollTo(0, 0);
  }, [view.step, view.fallback]);
  const inner = {
    start: null,
    lender: <LenderTurn {...{ view, judge, busy, send, say, play }} talk={talk(`answer as lender ${view.speaking_to}`)} />,
    readback: <ReadBack {...{ view, busy, say }} talk={talk("say yes or no")} />,
    accept: <AmountCards {...{ view, busy, send }} talk={talk("say yes for Meena")} />,
    pause: <MeenaPause {...{ view, busy, send, say }} talk={talk("answer for Meena")} />,
    done: <Finished {...{ view, judge, busy, send, playLender }} />,
  }[view.phase];
  return (
    <div className="dock" aria-busy={busy} ref={dock} tabIndex={-1}>
      {view.heard && <Heard {...{ heard: view.heard, busy, send }} />}
      {inner}
      <p className="thinking" role="status">
        {busy ? "Midas is working on it" : ""}
      </p>
    </div>
  );
}

/** What was just said aloud, big enough to check at a glance. */
function Heard({ heard, busy, send }: { heard: NonNullable<View["heard"]>; busy: boolean; send: Send }) {
  return (
    <div className="heard">
      <p>Midas heard {heard.who === "meena" ? "Meena" : `lender ${heard.who}`} say</p>
      <p className="heard-words" lang={langOf({ text: heard.text })}>
        {heard.text}
      </p>
      <button disabled={busy} onClick={() => send("/undo")}>
        Not what they said
      </button>
    </div>
  );
}

/** After a recording with no words in it. */
function Silence({ view }: { view: View }) {
  if (view.fallback === "again") return <p className="alert" role="alert">Midas did not hear any words. Please say it once more.</p>;
  if (view.fallback === "type" && view.phase !== "accept") return <p className="alert" role="alert">Midas still can't hear any words. Type the reply instead.</p>;
  return null;
}

type Say = (text: string) => Promise<boolean>;

function Typed({ label, view, busy, say, children }: { label: string; view: View; busy: boolean; say: Say; children?: ReactNode }) {
  const [text, setText] = useState("");
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (view.fallback === "type") box.current?.focus();
  }, [view.step, view.fallback]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (text.trim() && (await say(text))) setText("");
  }
  return (
    <form className="typed" onSubmit={submit}>
      <label>
        {label}
        <input ref={box} value={text} maxLength={500} autoComplete="off" onChange={(e) => setText(e.target.value)} />
      </label>
      <button className="main" disabled={busy || !text.trim()}>
        Say it
      </button>
      {children}
    </form>
  );
}

type Example = { say: string; language: string; meaning?: string; sound: string };
const voiced = (group: "demo" | "judge"): Example[] => lines[group].map((x, i) => ({ ...x, sound: `/audio/${group}-${i}.mp3` }));
const DEMO = voiced("demo");
const JUDGE = voiced("judge");

/** Lines to click, only for the family they were written for. */
function examples(view: View) {
  const { loans, opening, cash } = view;
  if (opening.one_by_one !== 31_500 || opening.together !== -500 || cash !== 25_000 || loans.C?.owed !== 20_000) return [];
  const again = view.next.action === "follow_up";
  if (view.speaking_to === "C" && view.asking === "frees") return again ? [DEMO[4]!, ...JUDGE] : [DEMO[2]!];
  if (view.speaking_to === "A" && view.asking === "joins") return [DEMO[0]!];
  if (view.speaking_to === "A" && view.asking === "takes") return [DEMO[1]!];
  if (view.speaking_to === "B" && view.asking === "takes") return [DEMO[3]!];
  return [];
}

type Turn = { view: View; judge: boolean; busy: boolean; send: Send; say: Say; play: Speaker["play"]; talk: ReactNode };

function LenderTurn({ view, judge, busy, send, say, play, talk }: Turn) {
  const id = view.speaking_to;
  const lost = view.fallback === "buttons";
  const end = view.log.at(-1);
  const last = end?.who === id ? end.text : null; // null: nothing was heard, so there are no words to try again
  const [open, setOpen] = useState(false);
  const ready = examples(view);
  const buttons = (
    <details open={lost || open} onToggle={(e) => !lost && setOpen(e.currentTarget.open)}>
      <summary>Answer with buttons</summary>
      <AnswerButtons {...{ view, busy, send }} />
    </details>
  );
  return (
    <>
      <h3>{judge ? `You are lender ${id}. Try to break the plan.` : `Answer as lender ${id}`}</h3>
      {lost && (
        <p className="alert" role="alert">
          {last ? "Midas could not turn that into an answer it can rely on." : "Midas could not use that recording."} Press what the lender meant, or say it
          another way.
        </p>
      )}
      {lost && buttons}
      <Silence view={view} />
      {talk}
      {ready.length > 0 && !lost && (
        <ul className="examples" aria-label="Example answers">
          {ready.map((x) => (
            <li key={x.say}>
              <button
                type="button"
                className="example-btn"
                disabled={busy}
                onClick={() => {
                  void say(x.say); // this silences Midas first
                  play([x.sound]);
                }}
              >
                <span className="example-icon">
                  <VolumeIcon />
                </span>
                <span className="example-copy">
                  <span lang={langOf({ text: x.say, language: x.language })}>{x.say}</span>
                  {x.meaning && <span className="meaning">{x.meaning}</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <Typed label="Type an answer in Hindi, Tamil or English" view={view} busy={busy} say={say}>
        {lost && last && (
          <button type="button" disabled={busy} onClick={() => say(last)}>
            Try the same words again
          </button>
        )}
      </Typed>
      {!lost && buttons}
    </>
  );
}

const LABELS: Label[] = ["yes", "yes_if", "needs_approval", "no"];

function AnswerButtons({ view, busy, send }: { view: View; busy: boolean; send: Send }) {
  const [amount, setAmount] = useState("");
  const topic = view.asking!;
  const question = QUESTION[topic];
  const given = amount === "" ? {} : { amount: Number(amount) };
  const wants = question ? topic !== "takes" : true;
  return (
    <form
      className="answers"
      onSubmit={(e) => {
        e.preventDefault();
        if (!question) void send("/answer", given);
      }}
    >
      {wants && (
        <label>
          {question ? "Fee in rupees, if they named one" : `The ${NUMBER[topic]}`}
          <input type="number" inputMode="numeric" min={0} max={10_000_000} step={1} required={!question} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </label>
      )}
      {question ? (
        <div className="row" role="group" aria-label={question}>
          {LABELS.map((answer) => (
            <button key={answer} type="button" disabled={busy} onClick={() => send("/answer", { answer, ...(answer.startsWith("yes") ? given : {}) })}>
              {ANSWER[answer] === "Refused" ? "No" : ANSWER[answer]}
            </button>
          ))}
        </div>
      ) : (
        <div className="row">
          <button className="main" disabled={busy || amount === ""}>
            Give this number
          </button>
          <button type="button" disabled={busy} onClick={() => send("/answer")}>
            They don't know
          </button>
        </div>
      )}
    </form>
  );
}

function ReadBack({ view, busy, say, talk }: { view: View; busy: boolean; say: Say; talk: ReactNode }) {
  return (
    <>
      <h3>Midas repeats the amount. Did it hear lender {view.speaking_to} correctly?</h3>
      <Silence view={view} />
      {view.fallback === "buttons" && <p className="alert" role="alert">Midas needs a yes, a no, or the right amount.</p>}
      <div className="row">
        <button className="main" disabled={busy} onClick={() => say("Haan")}>
          Yes, that is right
        </button>
        <button disabled={busy} onClick={() => say("Nahi")}>
          No, that is wrong
        </button>
      </div>
      {talk}
      <Typed label="Or type a reply" view={view} busy={busy} say={say} />
    </>
  );
}

function AmountCards({ view, busy, send, talk }: { view: View; busy: boolean; send: Send; talk: ReactNode }) {
  return (
    <>
      <h3>Meena checks each number before it is used</h3>
      <ul className="amounts">
        {view.waiting.map((w) => (
          <AmountCard key={w.id} item={w} busy={busy} send={send} />
        ))}
      </ul>
      <Silence view={view} />
      {view.waiting[0]?.amount !== null && talk}
      {view.fallback === "buttons" && <p className="alert" role="alert">Midas needs a yes or a no from Meena for the first number.</p>}
    </>
  );
}

function AmountCard({ item, busy, send }: { item: Waiting; busy: boolean; send: Send }) {
  const unknown = item.amount === null;
  const [fixing, setFixing] = useState(unknown);
  const [amount, setAmount] = useState("");
  const path = `/facts/${item.id}`;
  return (
    <li>
      <p className="what">
        Lender {item.loan}, {NUMBER[item.topic]}
      </p>
      {unknown ? (
        <p>Midas could not settle this number by voice. Type it if you have it in front of you.</p>
      ) : (
        <>
          <p className="amount">{isRupees(item.topic) ? <Rupees n={item.amount!} /> : amountText(item.topic, item.amount!)}</p>
          <p className="quote">
            They said: <q lang={langOf({ text: item.quote })}>{item.quote}</q>
          </p>
        </>
      )}
      {item.doubts.map((d) => (
        <p className="alert" key={d} role="alert">
          Check this one: {d}.
        </p>
      ))}
      {fixing ? (
        <form
          className="typed"
          onSubmit={(e) => {
            e.preventDefault();
            void send(path, { amount: Number(amount) });
          }}
        >
          <label>
            {isRupees(item.topic) ? "The right amount in rupees" : "The right number of days"}
            <input type="number" inputMode="numeric" min={0} max={10_000_000} step={1} required value={amount} onChange={(e) => setAmount(e.target.value)} />
          </label>
          <button className="main" disabled={busy || amount === ""}>
            Use this number
          </button>
          <button type="button" disabled={busy} onClick={() => (unknown ? send(path) : setFixing(false))}>
            {unknown ? "Leave it unknown" : "Back"}
          </button>
        </form>
      ) : (
        <div className="row">
          <button className="main" disabled={busy} onClick={() => send(path, { accept: true })}>
            Accept
          </button>
          <button disabled={busy} onClick={() => setFixing(true)}>
            Fix
          </button>
          <button disabled={busy} onClick={() => send(path)}>
            Ask again
          </button>
        </div>
      )}
    </li>
  );
}

function ToMeena({ say }: { say: View["say"] }) {
  return say.map((s) => (
    <div key={s.text}>
      <p className="tamil" lang="ta">
        {s.text}
      </p>
      <p className="meaning">{s.meaning}</p>
    </div>
  ));
}

function MeenaPause({ view, busy, send, say, talk }: { view: View; busy: boolean; send: Send; say: Say; talk: ReactNode }) {
  return (
    <>
      <h3>Explaining to Meena</h3>
      <ToMeena say={view.say} />
      <Silence view={view} />
      {view.fallback === "buttons" && <p className="alert" role="alert">Midas needs a yes or a no from Meena.</p>}
      <div className="row">
        <button className="main" disabled={busy} onClick={() => send("/go")}>
          Yes, carry on
        </button>
        <button disabled={busy} onClick={() => send("/go", { yes: false })}>
          Not now
        </button>
      </div>
      {talk}
      <Typed label="Or type Meena's reply in Tamil, Hindi or English" view={view} busy={busy} say={say} />
    </>
  );
}

function Finished({ view, judge, busy, send, playLender }: { view: View; judge: boolean; busy: boolean; send: Send; playLender: () => void }) {
  return (
    <>
      <h3>What Meena hears</h3>
      <ToMeena say={view.say} />
      <div className="row">
        {judge ? (
          <button className="main" disabled={busy} onClick={() => send("/restart")}>
            Give a different answer
          </button>
        ) : (
          <button className="main" disabled={busy} onClick={playLender}>
            Play the lender yourself
          </button>
        )}
      </div>
    </>
  );
}

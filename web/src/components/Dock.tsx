import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import lines from "../../../data/lines.json";
import type { Send } from "../App";
import type { Label, View, Waiting } from "../api";
import type { Mic } from "../useRecorder";
import type { Speaker } from "../useSpeaker";
import Midas, { moodOf, Rupees } from "./Midas";
import { againText, amountText, ANSWER, capital, CONDITION, conditionText, isOpen, isRupees, jewelsText, langOf, loansText, NUMBER, QUESTION, understoodText } from "../words";
import { MicIcon, VolumeIcon } from "./Icons";
import Talk from "./Talk";
import type { Asked } from "./WhatIf";

type Props = { view: View; judge: boolean; busy: boolean; send: Send; mic: Mic; play: Speaker["play"]; playLender: () => void; whatIf: (asked: Asked) => void; usual: Way; setUsual: (way: Way) => void };

export type Way = "pick" | "speak" | "type";
type Ways = { way: Way; choose: (way: Way) => void; canSpeak: boolean };

/** Everything a person can do right now, in the colour of the call pane around it. */
export default function Dock({ view, judge, busy, send, mic, play, playLender, whatIf, usual, setUsual }: Props) {
  // One way to answer shows at a time, and it stays from turn to turn. When Midas missed the words, the way out shows
  // until the visitor picks another.
  const turn = `${view.step}-${view.fallback}`;
  const [picked, setPicked] = useState<{ turn: string; way: Way } | null>(null);
  const canSpeak = view.voice !== "off";
  const dock = useRef<HTMLDivElement>(null);
  const wanted = picked?.turn === turn ? picked.way : view.fallback === "buttons" ? "pick" : view.fallback === "type" ? "type" : usual;
  const ways: Ways = {
    way: wanted === "speak" && !canSpeak ? "pick" : wanted,
    canSpeak,
    choose: (way) => {
      if (way !== "speak") mic.cancel(); // its button is going
      dock.current?.focus({ preventScroll: true }); // and so is the link just pressed
      setPicked({ turn, way });
      setUsual(way);
    },
  };
  const talk = (to: string) => <Talk {...{ voice: view.voice, mic, busy, to }} />;
  const say = (text: string) => send("/text", { text });
  // The controls just used are gone, so carry on from the title of the new step instead of the top of the page.
  useEffect(() => {
    if (document.activeElement === document.body) document.getElementById("call-title")?.focus({ preventScroll: true });
  }, []);
  // What went wrong is said at the top. When typing is the way out, the text box has already taken the focus.
  useEffect(() => {
    if (view.fallback !== "type") dock.current?.closest(".call")?.scrollTo(0, 0);
  }, [view.step, view.fallback]);
  const inner = {
    start: null,
    lender: <LenderTurn {...{ view, busy, send, say, play, ways }} talk={talk(view.own ? "say what they answered" : `answer as ${view.speaking_to === "meena" ? "Meena" : loansText(view, [view.speaking_to], "lender")}`)} />,
    readback: <ReadBack {...{ view, busy, say, ways }} talk={talk("say yes or no")} />,
    accept: <AmountCards {...{ view, busy, send, play }} talk={ways.way === "speak" && talk(view.own ? "say yes or no" : "say yes for Meena")} />,
    pause: <MeenaPause {...{ view, busy, send, say, play, ways }} talk={talk("answer for Meena")} />,
    done: <Finished {...{ view, judge, busy, send, play, playLender, whatIf }} />,
  }[view.phase];
  return (
    <div className="dock" aria-busy={busy} ref={dock} tabIndex={-1}>
      {view.heard && <Heard {...{ view, busy, send }} />}
      {inner}
      <p className="thinking" role="status">
        {busy ? "Midas is working on it" : ""}
      </p>
    </div>
  );
}

/** One way to answer, and under it a small line with the others. */
function Answer({ ways: { way, choose, canSpeak }, pick, speak, type, more, title = "Press to answer" }: { ways: Ways; pick: ReactNode; speak: ReactNode; type: ReactNode; more?: ReactNode; title?: string }) {
  const all: [Way, string][] = [["pick", "Press a button"], ...(canSpeak ? [["speak", "Speak"] as [Way, string]] : []), ["type", "Type"]];
  return (
    <>
      <h2 className="answer-title">{way === "pick" || title.endsWith("?") ? title : "Your answer"}</h2>
      {{ pick, speak, type }[way]}
      <div className="ways" role="group" aria-label="Other ways to answer">
        <span>Or</span>
        {way === "pick" && more}
        {all
          .filter(([id]) => id !== way)
          .map(([id, name]) => (
            <button key={id} type="button" className="plain icon-btn" onClick={() => choose(id)}>
              {id === "speak" && <MicIcon />}
              <span>{name}</span>
            </button>
          ))}
      </div>
    </>
  );
}

/** What was just said, and what Midas took from it. Spoken words are big enough to check at a glance; typed ones need no repeating. */
function Heard({ view, busy, send }: { view: View; busy: boolean; send: Send }) {
  const heard = view.heard!;
  const understood = understoodText(heard);
  if (heard.typed)
    return (
      <p className="understood">
        <span>
          <b>Midas understood</b> {understood}.
        </span>
        <button type="button" className="plain" disabled={busy} onClick={() => send("/undo")}>
          That's wrong
        </button>
      </p>
    );
  return (
    <div className="heard">
      <p>Midas heard {view.own ? "you" : heard.who === "meena" ? "Meena" : loansText(view, [heard.who], "lender")} say</p>
      <p className="heard-words" lang={langOf({ text: heard.text })}>
        {heard.text}
      </p>
      {understood && (
        <p>
          <b>Midas understood</b> {understood}.
        </p>
      )}
      <button disabled={busy} onClick={() => send("/undo")}>
        {view.own ? "Not what I said" : "Not what they said"}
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
  if (view.own) return [];
  const { loans, opening, cash } = view;
  if (opening.one_by_one !== 31_500 || opening.together !== -500 || cash !== 25_000 || loans.C?.owed !== 20_000) return [];
  const again = view.next.action === "follow_up";
  if (view.speaking_to === "C" && view.asking === "frees") return again ? [DEMO[4]!, ...JUDGE] : [DEMO[2]!];
  if (view.speaking_to === "A" && view.asking === "joins") return [DEMO[0]!];
  if (view.speaking_to === "A" && view.asking === "takes") return [DEMO[1]!];
  if (view.speaking_to === "B" && view.asking === "takes") return [DEMO[3]!];
  return [];
}

type Turn = { view: View; busy: boolean; send: Send; say: Say; play: Speaker["play"]; talk: ReactNode; ways: Ways };

function LenderTurn({ view, busy, send, say, play, talk, ways }: Turn) {
  const id = view.speaking_to;
  const lost = view.fallback === "buttons";
  const end = view.log.at(-1);
  const last = end?.who === id ? end.text : null; // null: nothing was heard, so there are no words to try again
  const ready = examples(view);
  const plain = lost || ready.length === 0; // nothing else to press, so the buttons are not folded away
  const [others, setOthers] = useState(false);
  return (
    <>
      {lost && (
        <p className="alert" role="alert">
          {QUESTION[view.asking!] ? "Press what the lender meant" : "Midas needs the exact number. Put it in the box"}, or say it {last ? "another way" : "again"}.
        </p>
      )}
      <Silence view={view} />
      <Answer
        ways={ways}
        speak={talk}
        title={view.own ? "What did they say?" : QUESTION[view.asking!] ? undefined : "Your answer"} // a number is typed, even there
        more={
          !plain && (
            <button type="button" className="plain" aria-expanded={others} onClick={() => setOthers(!others)}>
              {others ? "Fewer answers" : "Other answers"}
            </button>
          )
        }
        pick={
          <>
            {ready.length > 0 && !lost && (
              <ul className="examples" aria-label="Example answers">
                {ready.map((x) => (
                  <li key={x.say}>
                    <button
                      type="button"
                      className={ready.length === 1 ? "example-btn main" : "example-btn"}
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
                        {x.meaning && <span>{x.meaning}</span>}
                        <span className={x.meaning && "meaning"} lang={langOf({ text: x.say, language: x.language })}>
                          {x.say}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {(plain || others) && <AnswerButtons {...{ view, busy, send }} />}
          </>
        }
        type={
          <Typed label={`${view.own ? "Their answer" : "Your answer"}, in Hindi, Tamil or English`} view={view} busy={busy} say={say}>
            {lost && last && (
              <button type="button" disabled={busy} onClick={() => say(last)}>
                Try the same words again
              </button>
            )}
          </Typed>
        }
      />
    </>
  );
}

const LABELS: Label[] = ["yes", "yes_if", "needs_approval", "no"];

function AnswerButtons({ view, busy, send }: { view: View; busy: boolean; send: Send }) {
  const [amount, setAmount] = useState("");
  const [iffy, setIffy] = useState(false); // "Yes, with a condition" was pressed, so what is it?
  const [condition, setCondition] = useState("");
  const topic = view.asking!;
  const question = QUESTION[topic];
  if (iffy)
    return (
      <form
        className="typed"
        onSubmit={(e) => {
          e.preventDefault();
          void send("/answer", { answer: "yes_if", condition });
        }}
      >
        <label>
          What is the condition?
          <input autoFocus required maxLength={200} pattern=".*\S.*" autoComplete="off" value={condition} onChange={(e) => setCondition(e.target.value)} />
        </label>
        <button className="main" disabled={busy}>
          Save the condition
        </button>
        <button type="button" disabled={busy} onClick={() => send("/answer", { answer: "yes_if" })}>
          {view.own ? "They didn't say" : "Leave it open"}
        </button>
        <button type="button" className="plain" onClick={() => setIffy(false)}>
          Back
        </button>
      </form>
    );
  return (
    <form
      className="answers"
      onSubmit={(e) => {
        e.preventDefault();
        void send("/answer", { amount: Number(amount) });
      }}
    >
      {!question && (
        <label>
          The {NUMBER[topic]}
          <input type="number" inputMode="numeric" min={0} max={10_000_000} step={1} required value={amount} onChange={(e) => setAmount(e.target.value)} />
        </label>
      )}
      {question ? (
        <div className="row" role="group" aria-label={question}>
          {LABELS.map((answer) => (
            <button key={answer} type="button" disabled={busy} onClick={() => (answer === "yes_if" ? setIffy(true) : send("/answer", { answer }))}>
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

function ReadBack({ view, busy, say, talk, ways }: { view: View; busy: boolean; say: Say; talk: ReactNode; ways: Ways }) {
  return (
    <>
      <Silence view={view} />
      {view.fallback === "buttons" && <p className="alert" role="alert">Midas needs a yes, a no, or the right amount.</p>}
      <Answer
        ways={ways}
        pick={
          <div className="row">
            <button className="main" disabled={busy} onClick={() => say("Haan")}>
              Yes, that is right
            </button>
            <button disabled={busy} onClick={() => say("Nahi")}>
              No, that is wrong
            </button>
          </div>
        }
        speak={talk}
        type={<Typed label="Yes, no, or the right amount" view={view} busy={busy} say={say} />}
      />
    </>
  );
}

function AmountCards({ view, busy, send, play, talk }: { view: View; busy: boolean; send: Send; play: Speaker["play"]; talk: ReactNode }) {
  return (
    <>
      {view.say.length > 0 && <ToMeena view={view} play={play} />}
      <ul className="amounts">
        {view.waiting.map((w) => (
          <AmountCard key={w.id} view={view} item={w} busy={busy} send={send} />
        ))}
      </ul>
      <Silence view={view} />
      {view.waiting[0]?.amount !== null && talk}
      {view.fallback === "buttons" && <p className="alert" role="alert">{view.own ? "Press what to do with this number." : "Midas needs a yes or a no from Meena for the first number."}</p>}
    </>
  );
}

function AmountCard({ view, item, busy, send }: { view: View; item: Waiting; busy: boolean; send: Send }) {
  const unknown = item.amount === null;
  const [fixing, setFixing] = useState(unknown);
  const [amount, setAmount] = useState("");
  const path = `/facts/${item.id}`;
  return (
    <li>
      <p className="what">
        {capital(loansText(view, [item.loan], "lender"))}, {NUMBER[item.topic]}
      </p>
      {unknown ? (
        <p>Midas could not settle this number by voice. Type it if you have it in front of you.</p>
      ) : (
        <>
          <p className="amount">{isRupees(item.topic) ? <Rupees n={item.amount!} /> : amountText(item.topic, item.amount!)}</p>
          {item.quote !== amountText(item.topic, item.amount!) && (
            <p className="quote">
              They said: <q lang={langOf({ text: item.quote })}>{item.quote}</q>
            </p>
          )}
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
          {!(view.own && item.doubts.length > 0) && ( // pressing it would only show the same doubt again
            <button className="main" disabled={busy} onClick={() => send(path, { accept: true })}>
              Accept
            </button>
          )}
          <button className={view.own && item.doubts.length > 0 ? "main" : undefined} disabled={busy} onClick={() => setFixing(true)}>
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

/** Midas tells Meena, in Tamil. To someone about their own loans he writes in English, with the Tamil one press away. */
function ToMeena({ view, play }: { view: View; play: Speaker["play"] }) {
  return (
    <Midas mood={moodOf(view)}>
      {view.say.map((s) => view.own ? (
        <div key={s.text}>
          <p className="mine">{s.meaning}</p>
          <details>
            <summary lang="ta">தமிழில்</summary>
            <p className="tamil" lang="ta">
              {s.text}
            </p>
            {s.audio && (
              <button type="button" className="plain icon-btn" onClick={() => play([s.audio], true)}>
                <VolumeIcon />
                <span lang="ta">கேட்க</span>
              </button>
            )}
          </details>
        </div>
      ) : (
        <div key={s.text}>
          <p className="tamil" lang="ta">
            {s.text}
          </p>
          <p className="meaning">{s.meaning}</p>
        </div>
      ))}
    </Midas>
  );
}

function MeenaPause({ view, busy, send, say, play, talk, ways }: { view: View; busy: boolean; send: Send; say: Say; play: Speaker["play"]; talk: ReactNode; ways: Ways }) {
  return (
    <>
      <ToMeena view={view} play={play} />
      <Silence view={view} />
      {view.fallback === "buttons" && <p className="alert" role="alert">Midas needs a yes or a no from Meena.</p>}
      <Answer
        ways={ways}
        pick={
          <div className="row">
            <button className="main" disabled={busy} onClick={() => send("/go")}>
              Yes, carry on
            </button>
            <button disabled={busy} onClick={() => send("/go", { yes: false })}>
              Not now
            </button>
          </div>
        }
        speak={talk}
        type={<Typed label="Meena's reply, in Tamil, Hindi or English" view={view} busy={busy} say={say} />}
      />
    </>
  );
}

/** The visitor's own plan: what is still open, and the way back into it when a lender has answered. */
function MyPlan({ view, busy, send, play, whatIf }: { view: View; busy: boolean; send: Send; play: Speaker["play"]; whatIf: (asked: Asked) => void }) {
  const { next } = view;
  const more = next.action === "ask" || next.action === "get_detail";
  const open = [
    ...view.answers.filter((a) => a.label === "needs_approval" || a.label === "unclear").map((a) => ({ ...a, what: QUESTION[a.topic]!, now: ANSWER[a.label] })),
    ...view.conditions.filter(isOpen).map((c) => ({ ...c, what: QUESTION[c.topic]!, now: `${CONDITION[c.state]}: ${conditionText(c.text)}` })),
    ...view.yeses
      .filter((y) => y.said && !view.conditions.some((c) => isOpen(c) && c.loan === y.loan && c.topic === y.topic))
      .map((y) => ({ ...y, what: QUESTION[y.topic]!, now: "Said yes, but not in writing" })),
    ...(more ? [] : view.plus).map((p) => ({ ...p, what: capital(NUMBER[p.topic]!), now: "Not known yet" })),
  ];
  const unsent = (kind: string) => view.letters.filter((l) => l.kind === kind && !l.confirmed).map((l) => l.loan);
  const [toSend, moreTime] = [unsent("plan"), unsent("more_time")];
  const takers = [...new Set(view.plan.moves.map(([, , to]) => to))].filter((to) => toSend.includes(to));
  return (
    <>
      <ToMeena view={view} play={play} />
      {more && (
        <button className="main big" disabled={busy} onClick={() => send("/go")}>
          Ask {loansText(view, [next.loan!], "lender")}
        </button>
      )}
      {view.again.length > 0 && (
        <div className="next-steps">
          <h2>Ask these again</h2>
          <p>You changed your loans, so these answers no longer fit.</p>
          <ul>
            {againText(view).map((line) => (
              <li key={line}>{line}.</li>
            ))}
          </ul>
        </div>
      )}
      {open.length > 0 && (
        <div className="still-open">
          <h2>Still to settle</h2>
          <ul>
            {open.map(({ loan, topic, what, now }) => (
              <li key={loan + topic}>
                <p>
                  <b>{capital(loansText(view, [loan], "lender"))}</b>
                  <span>
                    {what}. {now}.
                  </span>
                </p>
                <div className="row">
                  <button type="button" disabled={busy} onClick={() => send("/ask", { loan, topic })}>
                    They answered
                  </button>
                  {view.yeses.some((y) => y.loan === loan && y.topic === topic) && (
                    <button type="button" className="plain" onClick={() => whatIf({ loan, topic })}>
                      What if they say no?
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
      {!more && (toSend.length > 0 || moreTime.length > 0) && (
        <div className="next-steps">
          <h2>What to do next</h2>
          <ol>
            {toSend.length > 0 && (
              <li>
                Send {loansText(view, toSend, "lender")} {toSend.length === 1 ? "its letter" : "their letters"}. When {toSend.length === 1 ? "it" : "each"} writes back, mark {toSend.length === 1 ? "the" : "its"} letter as confirmed.
              </li>
            )}
            {moreTime.length > 0 && (
              <li>
                Ask {loansText(view, moreTime, "lender")} for more time with {moreTime.length === 1 ? "its letter" : "their letters"}. If {moreTime.length === 1 ? "it agrees" : "one agrees"}, put the new number of days beside its letter.
              </li>
            )}
            {takers.map((to) => (
              <li key={to}>
                After {loansText(view, [to], "lender")} confirms in writing that it takes {jewelsText(view.plan.moves.filter((m) => m[2] === to).map(([name]) => name))}
                {view.conditions.some((c) => c.loan === to && isOpen(c)) && " and that its condition is met"}, review the move.
              </li>
            ))}
            <li>Pay or move gold only after they confirm in writing.</li>
          </ol>
        </div>
      )}
    </>
  );
}

function Finished({ view, judge, busy, send, play, playLender, whatIf }: { view: View; judge: boolean; busy: boolean; send: Send; play: Speaker["play"]; playLender: () => void; whatIf: (asked: Asked) => void }) {
  if (view.own) return <MyPlan {...{ view, busy, send, play, whatIf }} />;
  return (
    <>
      <ToMeena view={view} play={play} />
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

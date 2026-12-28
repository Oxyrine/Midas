import { useEffect, useRef, useState } from "react";
import { change, readCall, Refused, speak, startCall, type Saved, type View } from "./api";
import CallPane from "./components/CallPane";
import LoanBoard from "./components/LoanBoard";
import Opening from "./components/Opening";
import About, { SiteFooter } from "./components/About";
import Header from "./components/Header";
import HouseholdForm from "./components/HouseholdForm";
import Letters from "./components/Letters";
import Steps from "./components/Steps";
import PlanPane from "./components/PlanPane";
import Reasons from "./components/Reasons";
import WhatIf, { type Asked } from "./components/WhatIf";
import { RefreshIcon, UndoIcon, VolumeIcon, VolumeOffIcon } from "./components/Icons";
import { keepPlan, keptPlan, keptSummary, staleSince } from "./plan";
import { useRecorder } from "./useRecorder";
import { useSpeaker } from "./useSpeaker";

export type Send = (path: string, body?: object, method?: string) => Promise<boolean>;

const SAVED = "midas-call";
type Start = "meena" | "judge";

function saved(): { id: string; start: Start; own?: boolean } | null {
  try {
    return JSON.parse(sessionStorage.getItem(SAVED) ?? "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [view, setView] = useState<View | null>(null);
  const [start, setStart] = useState<Start>(saved()?.start ?? "meena");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [ended, setEnded] = useState(false);
  const [editing, setEditing] = useState(false); // the form for the visitor's own loans is open
  const [language, setLanguage] = useState("ta-IN"); // for letters: what a visitor picks on the opening screen still holds after the calls
  const [asked, setAsked] = useState<Asked>(null); // the "What if they say no?" on screen
  const working = useRef(false);
  const speaker = useSpeaker();
  const play = useRef(speaker.play);
  play.current = speaker.play; // the visitor may mute while a request is on its way

  /** One request at a time. Whatever comes back is the whole page, and Midas says its new lines aloud. */
  async function run(get: () => Promise<View>, aloud = true) {
    if (working.current) return false;
    working.current = true;
    speaker.stop(); // the visitor has moved on
    recorder.cancel(); // a recording still running answers a question that is gone
    setBusy(true);
    setNote("");
    try {
      const now = await get();
      // after the calls end, only the letters change, so what Meena heard is not said again. With the visitor's own loans Midas
      // speaks only when asked to: they may not have rung the lender yet
      if (aloud && !now.own && !(view?.phase === "done" && now.phase === "done")) play.current(now.say.map((line) => line.audio));
      show(now);
      return true;
    } catch (e) {
      const problem = e instanceof Refused ? e : new Refused("Something went wrong on this page. Reload it to carry on.");
      if (problem.page) show(problem.page);
      const plan = keptPlan();
      if (problem.gone && plan && (view?.own ?? saved()?.own)) {
        try {
          show(await startCall("meena", plan)); // the server forgot, the browser did not
          if (view) setNote("Midas had restarted, so it opened your saved plan again. Please do that last step once more.");
        } catch {
          setEnded(true);
        }
      } else if (problem.gone) setEnded(true);
      else setNote(problem.message);
      return false;
    } finally {
      working.current = false;
      setBusy(false);
    }
  }

  function show(now: View, who = start) {
    sessionStorage.setItem(SAVED, JSON.stringify({ id: now.id, start: who, own: now.own }));
    if (now.own) keepPlan(now);
    setAsked(null); // that preview was about the plan before this
    setView(now);
  }

  const begin = (who: Start, plan?: Saved) =>
    run(async () => {
      const v = await startCall(who, plan);
      setStart(who);
      show(v, who);
      setEnded(false);
      setEditing(false);
      scrollTo(0, 0);
      return v;
    });

  /** The visitor's own plan, perhaps days later. */
  async function reopen(plan: Saved) {
    const since = staleSince(keptSummary());
    if ((await begin("meena", plan)) && since)
      setNote(`You last changed this plan on ${since}. Since then interest has been added and there are fewer working days left. Check both in My loans before you rely on it.`);
  }

  useEffect(() => {
    const old = saved();
    if (old) void run(() => readCall(old.id), false);
    else void begin("meena");
  }, []);

  const send: Send = (path, body, method) => run(() => change(view!, path, body, method));
  async function sendClip(clip: Blob) {
    const before = view!;
    if (await run(() => speak(before, clip))) return;
    // it never arrived, or took too long, so the same question stays and the answer buttons open
    setView((now) => (now === before ? { ...now, fallback: "buttons" } : now));
  }
  const recorder = useRecorder((clip) => void sendClip(clip));
  const mic = {
    ...recorder,
    press: () => {
      speaker.stop(); // or Midas would hear itself
      recorder.press();
    },
  };

  if (ended)
    return (
      <main className="message green">
        <h1>This call ended because Midas restarted</h1>
        <p>Midas keeps the sample family's calls in memory only, so nothing from it was saved.</p>
        <button className="main" disabled={busy} onClick={() => begin(start)}>
          Start again
        </button>
        {note && <p role="alert">{note}</p>}
      </main>
    );

  if (!view)
    return (
      <main className="message green">
        <h1>Midas</h1>
        {note ? (
          <>
            <p role="alert">{note}</p>
            <button className="main" disabled={busy} onClick={() => begin("meena")}>
              Try again
            </button>
          </>
        ) : (
          <p role="status">Opening the family's loans.</p>
        )}
      </main>
    );

  const opening = view.phase === "start";
  const home = opening && !view.own;
  const edit = () => {
    mic.turnOff(); // the form has a microphone of its own
    setEditing(true);
  };
  const forget = () => {
    if (!confirm("Delete your plan from this browser? This can't be undone.")) return;
    keepPlan(null);
    void begin("meena");
  };
  if (editing)
    return (
      <div className="app green">
        <Header wide={false}>{null}</Header>
        {note && (
          <p className="note" role="alert">
            {note}
          </p>
        )}
        <Steps view={null} busy={busy} />
        <HouseholdForm view={view} busy={busy} send={send} done={() => setEditing(false)} />
      </div>
    );
  return (
    <div className={opening ? "app green" : "app"}>
      <a className="skip" href="#main">
        Skip to the main part
      </a>
      <Header wide={home}>
        <button type="button" className="icon-btn sound" title={speaker.muted ? "Unmute" : "Mute"} onClick={speaker.toggle}>
          {speaker.muted ? <VolumeOffIcon width={20} height={20} /> : <VolumeIcon width={20} height={20} />}
          <span className="hidden">{speaker.muted ? "Unmute" : "Mute"}</span>
        </button>
        {(mic.state === "on" || mic.state === "recording") && (
          <button type="button" onClick={mic.turnOff}>
            Turn off mic
          </button>
        )}
        {!home && (
          <>
            {!opening && (
              <button type="button" className="icon-btn" disabled={busy || !view.can_undo} onClick={() => send("/undo")}>
                <UndoIcon />
                <span>Undo</span>
              </button>
            )}
            {view.own && !opening && (
              <button type="button" disabled={busy} onClick={edit}>
                My loans
              </button>
            )}
            <button type="button" className="icon-btn" disabled={busy} onClick={() => begin("meena")}>
              {!view.own && <RefreshIcon />}
              <span>{view.own ? "Close plan" : "Start over"}</span>
            </button>
          </>
        )}
      </Header>
      {note && (
        <p className="note" role="alert">
          {note}
        </p>
      )}
      {view.own && <Steps view={view} busy={busy} edit={edit} />}
      {opening ? (
        <>
          <Opening
            key={view.id}
            view={view}
            busy={busy}
            send={send}
            edit={edit}
            kept={view.own ? null : keptPlan()}
            open={(plan) => void reopen(plan)}
            forget={forget}
            playLender={() => begin("judge")}
            setLanguage={setLanguage}
          />
          {home && <About languages={view.letter_languages} language={language} setLanguage={setLanguage} />}
        </>
      ) : (
        <main id="main" className="desk">
          <CallPane key={view.id} view={view} judge={start === "judge"} busy={busy} send={send} mic={mic} play={speaker.play} playLender={() => begin("judge")} whatIf={setAsked} />
          <div className="work">
            <PlanPane key={view.id} view={view} />
            <WhatIf view={view} asked={asked} ask={setAsked} />
            <Reasons key={`why-${view.id}`} view={view} />
            <LoanBoard view={view} />
            {view.phase === "done" && view.letters.length > 0 && <Letters view={view} items={view.letters} busy={busy} send={send} language={language} setLanguage={setLanguage} />}
          </div>
        </main>
      )}
      {home ? (
        <SiteFooter />
      ) : (
        <footer className="foot">
          {view.own ? (
            <>
              <span>Midas rings nobody and sends nothing. This is a sum, not financial advice.</span>
              <button type="button" className="plain" disabled={busy} onClick={forget}>
                Delete my plan
              </button>
            </>
          ) : (
            <span>Lenders are simulated in this version. This is not financial advice.</span>
          )}
          {view.mode === "replay" && <span>Offline copy: if Midas misses an answer, press a button instead.</span>}
          {view.mode !== "replay" && view.credits_left <= 0 && <span>Midas can't take new wording right now. The answer buttons still work.</span>}
          <a href="/privacy/" target="_blank" rel="noreferrer">
            Privacy and use
          </a>
        </footer>
      )}
    </div>
  );
}

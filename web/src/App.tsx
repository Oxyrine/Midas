import { useEffect, useRef, useState } from "react";
import { change, readCall, Refused, speak, startCall, type View } from "./api";
import CallPane from "./components/CallPane";
import LoanBoard from "./components/LoanBoard";
import Opening from "./components/Opening";
import About, { SiteFooter } from "./components/About";
import Header from "./components/Header";
import Letters from "./components/Letters";
import PlanPane from "./components/PlanPane";
import { RefreshIcon, UndoIcon, VolumeIcon, VolumeOffIcon } from "./components/Icons";
import { useRecorder } from "./useRecorder";
import { useSpeaker } from "./useSpeaker";

export type Send = (path: string, body?: object, method?: string) => Promise<boolean>;

const SAVED = "midas-call";
type Start = "meena" | "judge";

function saved(): { id: string; start: Start } | null {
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
  const [language, setLanguage] = useState("ta-IN"); // for letters: what a visitor picks on the opening screen still holds after the calls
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
      // after the calls end, only the letters change, so what Meena heard is not said again
      if (aloud && !(view?.phase === "done" && now.phase === "done")) play.current(now.say.map((line) => line.audio));
      setView(now);
      return true;
    } catch (e) {
      const problem = e instanceof Refused ? e : new Refused("Something went wrong on this page. Reload it to carry on.");
      if (problem.page) setView(problem.page);
      if (problem.gone) setEnded(true);
      else setNote(problem.message);
      return false;
    } finally {
      working.current = false;
      setBusy(false);
    }
  }

  const begin = (who: Start) =>
    run(async () => {
      const v = await startCall(who);
      sessionStorage.setItem(SAVED, JSON.stringify({ id: v.id, start: who }));
      setStart(who);
      setEnded(false);
      return v;
    });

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
        <p>Midas keeps calls in memory only, so nothing from it was saved.</p>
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
          <p role="status">Opening the family's loans. The first visit can take about a minute.</p>
        )}
      </main>
    );

  const opening = view.phase === "start";
  return (
    <div className={opening ? "app green" : "app"}>
      <a className="skip" href="#main">
        Skip to the main part
      </a>
      <Header wide={opening}>
        <button type="button" className="icon-btn sound" title={speaker.muted ? "Unmute" : "Mute"} onClick={speaker.toggle}>
          {speaker.muted ? <VolumeOffIcon width={20} height={20} /> : <VolumeIcon width={20} height={20} />}
          <span className="hidden">{speaker.muted ? "Unmute" : "Mute"}</span>
        </button>
        {(mic.state === "on" || mic.state === "recording") && (
          <button type="button" onClick={mic.turnOff}>
            Turn off mic
          </button>
        )}
        {!opening && (
          <>
            <button type="button" className="icon-btn" disabled={busy || !view.can_undo} onClick={() => send("/undo")}>
              <UndoIcon />
              <span>Undo</span>
            </button>
            <button type="button" className="icon-btn" disabled={busy} onClick={() => begin("meena")}>
              <RefreshIcon />
              <span>Start over</span>
            </button>
          </>
        )}
      </Header>
      {note && (
        <p className="note" role="alert">
          {note}
        </p>
      )}
      {opening ? (
        <>
          <Opening view={view} busy={busy} send={send} turnOffMic={mic.turnOff} playLender={() => begin("judge")} setLanguage={setLanguage} />
          <About languages={view.letter_languages} language={language} setLanguage={setLanguage} />
        </>
      ) : (
        <main id="main" className="desk">
          <CallPane key={view.id} view={view} judge={start === "judge"} busy={busy} send={send} mic={mic} play={speaker.play} playLender={() => begin("judge")} />
          <div className="work">
            <PlanPane key={view.id} view={view} />
            <LoanBoard view={view} />
            {view.phase === "done" && view.letters.length > 0 && <Letters view={view} items={view.letters} busy={busy} send={send} language={language} setLanguage={setLanguage} />}
          </div>
        </main>
      )}
      {opening ? (
        <SiteFooter />
      ) : (
        <footer className="foot">
          <span>Lenders are simulated in this version. This is not financial advice.</span>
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

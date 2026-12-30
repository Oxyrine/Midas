import { useEffect, useRef } from "react";
import type { View } from "../api";
import type { Screen } from "../screen";
import type { Mic } from "../useRecorder";
import { MicIcon } from "./Icons";

type Props = { voice: View["voice"]; mic: Mic; busy: boolean; t: Screen; /** what the button says: hold or tap to do what */ hold: string };

const TYPING = "input, textarea, select, [contenteditable]";

/** Hold to talk, or tap to start and tap to send. The space bar does the same wherever it has no other job.
    Everything here can also be typed or pressed, so it may be missing without stopping anyone. */
export default function Talk({ voice, mic, busy, t, hold }: Props) {
  const button = useRef<HTMLButtonElement>(null);
  const now = useRef({ mic, busy });
  now.current = { mic, busy };

  useEffect(() => {
    let held = false;
    function down(e: KeyboardEvent) {
      const at = e.target as Element;
      const { mic, busy } = now.current;
      if (at.closest(TYPING)) return mic.cancel(); // they chose to type instead
      const ours = at === button.current ? e.key === " " || e.key === "Enter" : e.key === " " && !at.closest("button, a, summary");
      if (!ours || !button.current || e.ctrlKey || e.altKey || e.metaKey) return;
      e.preventDefault(); // or the page scrolls
      if (e.repeat || busy) return;
      held = true;
      mic.press();
    }
    function letGo() {
      if (held) now.current.mic.release();
      held = false;
    }
    function up(e: KeyboardEvent) {
      if (!held || (e.key !== " " && e.key !== "Enter")) return;
      e.preventDefault(); // or the button is clicked as well
      letGo();
    }
    document.addEventListener("keydown", down);
    document.addEventListener("keyup", up);
    window.addEventListener("blur", letGo); // the key comes up in another window
    return () => {
      document.removeEventListener("keydown", down);
      document.removeEventListener("keyup", up);
      window.removeEventListener("blur", letGo);
    };
  }, []);

  if (voice === "off") return null;
  if (voice === "used_up") return <p className="small">{t.mic_used_up}</p>;
  if (mic.state === "missing") return <p className="small">{t.mic_missing}</p>;
  if (mic.state === "refused")
    return (
      <p className="small" role="status">
        {t.mic_blocked}
      </p>
    );
  if (mic.state === "off" || mic.state === "asking")
    return (
      <div className="mic">
        <button type="button" className="main icon-btn" disabled={mic.state === "asking"} onClick={mic.turnOn}>
          <MicIcon />
          <span>{mic.state === "asking" ? t.mic_wait : t.mic_on}</span>
        </button>
        <p className="small">{t.mic_sent}</p>
      </div>
    );

  const recording = mic.state === "recording";
  return (
    <div className="mic">
      <button
        type="button"
        ref={button}
        className={recording ? "main talk recording icon-btn" : "main talk icon-btn"}
        disabled={busy}
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          e.currentTarget.setPointerCapture(e.pointerId); // the finger may slide off before it lifts
          mic.press();
        }}
        onPointerUp={mic.release}
        onPointerCancel={mic.release}
        onBlur={mic.release}
        onClick={(e) => {
          if (e.detail > 0) return; // a real press, already handled
          mic.press(); // a screen reader's click is a tap
          mic.release();
        }}
        onContextMenu={(e) => e.preventDefault()} // a long press on a phone
      >
        <MicIcon />
        <span>{!recording ? hold : mic.tapped ? t.listening_tap : t.listening_hold}</span>
      </button>
      <p className="small" role="status">
        {recording ? t.stops : mic.tooShort ? t.too_short : ""}
      </p>
    </div>
  );
}

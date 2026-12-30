import { useEffect, useRef } from "react";
import type { View } from "../api";
import type { Mic } from "../useRecorder";
import { MicIcon } from "./Icons";

type Props = { voice: View["voice"]; mic: Mic; busy: boolean; /** what holding the button is for, such as "answer as lender C" */ to: string };

const TYPING = "input, textarea, select, [contenteditable]";

/** Hold to talk, or tap to start and tap to send. The space bar does the same wherever it has no other job.
    Everything here can also be typed or pressed, so it may be missing without stopping anyone. */
export default function Talk({ voice, mic, busy, to }: Props) {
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
  if (voice === "used_up") return <p className="small">This rescue has used all its recordings. Type or press the rest.</p>;
  if (mic.state === "missing") return <p className="small">Midas can't find a microphone in this browser. Type or press the answer.</p>;
  if (mic.state === "refused")
    return (
      <p className="small" role="status">
        The microphone is blocked. Type or press the answer, or allow it in your browser's site settings and reload.
      </p>
    );
  if (mic.state === "off" || mic.state === "asking")
    return (
      <div className="mic">
        <button type="button" className="main icon-btn" disabled={mic.state === "asking"} onClick={mic.turnOn}>
          <MicIcon />
          <span>{mic.state === "asking" ? "Waiting for your browser" : "Turn on the microphone"}</span>
        </button>
        <p className="small">Your voice is sent to Sarvam to be turned into text. Leave out names, phone numbers and loan numbers.</p>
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
        <span>{!recording ? `Hold or tap to ${to}` : mic.tapped ? "Listening. Tap to send." : "Listening. Let go to send."}</span>
      </button>
      <p className="small" role="status">
        {recording ? "Recording stops and sends by itself after 25 seconds." : mic.tooShort ? "That was too short. Hold the button while you speak, or tap, speak and tap again." : ""}
      </p>
    </div>
  );
}

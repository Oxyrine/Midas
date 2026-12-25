import type { KeyboardEvent } from "react";
import type { View } from "../api";
import type { Mic } from "../useRecorder";

type Props = { voice: View["voice"]; mic: Mic; busy: boolean; /** what holding the button is for, such as "answer as lender C" */ to: string };

/** Hold to talk. Everything here can also be typed or pressed, so it may be missing without stopping anyone. */
export default function Talk({ voice, mic, busy, to }: Props) {
  if (voice === "off") return null;
  if (voice === "used_up") return <p className="mic-note">This rescue has used all its recordings. Type or press the rest.</p>;
  if (mic.state === "missing") return <p className="mic-note">Midas can't find a microphone in this browser. Type or press the answer.</p>;
  if (mic.state === "refused")
    return (
      <p className="mic-note" role="status">
        The microphone is blocked. Type or press the answer, or allow it in your browser's site settings and reload.
      </p>
    );
  if (mic.state === "off" || mic.state === "asking")
    return (
      <div className="mic">
        <button className="main" disabled={mic.state === "asking"} onClick={mic.turnOn}>
          {mic.state === "asking" ? "Waiting for your browser" : "Turn on the microphone"}
        </button>
        <p className="mic-note">Your voice is sent to Sarvam to be turned into text. Use made-up details only.</p>
      </div>
    );

  const key = (go: () => void) => (e: KeyboardEvent) => {
    if (e.key !== " " && e.key !== "Enter") return;
    e.preventDefault();
    if (!e.repeat) go();
  };
  const recording = mic.state === "recording";
  return (
    <div className="mic">
      <button
        className={recording ? "main talk recording" : "main talk"}
        disabled={busy}
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          e.currentTarget.setPointerCapture(e.pointerId); // the finger may slide off before it lifts
          mic.start();
        }}
        onPointerUp={mic.stop}
        onPointerCancel={mic.stop}
        onKeyDown={key(mic.start)}
        onKeyUp={key(mic.stop)}
        onBlur={mic.stop}
        onContextMenu={(e) => e.preventDefault()} // a long press on a phone
      >
        {recording ? "Listening. Let go to send." : `Hold to ${to}`}
      </button>
      <p className="mic-note" role="status">
        {mic.tooShort ? "That was too short. Hold the button until you finish speaking." : ""}
      </p>
    </div>
  );
}

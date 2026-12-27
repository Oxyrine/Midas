import { useCallback, useEffect, useRef, useState } from "react";

const LONGEST = 25_000; // milliseconds. Sarvam takes 30 seconds at most
const SHORT = 400; // a quicker press is a tap, and a quicker recording holds no words
const BITS = 32_000; // a second: plenty for speech, and 25 seconds stays near 100 KB

export type Mic = {
  state: "off" | "asking" | "on" | "recording" | "refused" | "missing";
  /** Recording was started by a tap, so it goes on until the next one. */
  tapped: boolean;
  /** The last recording was too short to hold any words. */
  tooShort: boolean;
  turnOn: () => Promise<void>;
  turnOff: () => void;
  /** The talk button goes down: start recording, or end and send what a tap started. */
  press: () => void;
  /** The button comes up: send it, unless that was only a tap. */
  release: () => void;
  /** Ends the recording and throws it away. */
  cancel: () => void;
};

const kind = () => ["audio/webm;codecs=opus", "audio/mp4"].find((t) => window.MediaRecorder?.isTypeSupported(t));

/** One microphone for the whole visit. onClip gets each finished recording. */
export function useRecorder(onClip: (clip: Blob) => void): Mic {
  const [state, setState] = useState<Mic["state"]>(() => (navigator.mediaDevices && kind() ? "off" : "missing"));
  const [tooShort, setTooShort] = useState(false);
  const [tapped, setTapped] = useState(false);
  const down = useRef(0); // when the button was pressed, or 0 if it is not held
  const gone = useRef(false); // the form that asked for the microphone has closed
  const stream = useRef<MediaStream>(null);
  const recorder = useRef<MediaRecorder>(null);
  const send = useRef(onClip);
  send.current = onClip;

  const cancel = useCallback(() => {
    const r = recorder.current;
    if (!r) return;
    recorder.current = null; // so onstop drops the clip
    if (r.state === "recording") r.stop();
    setState("on");
  }, []);

  const turnOff = useCallback(() => {
    if (!stream.current) return; // "missing" and "refused" must stay on the page
    cancel();
    stream.current.getTracks().forEach((t) => t.stop());
    stream.current = null;
    setState("off");
  }, [cancel]);

  const turnOn = useCallback(async () => {
    setState("asking");
    try {
      const got = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
      if (gone.current) return got.getTracks().forEach((t) => t.stop()); // allowed too late: nobody is left to turn it off
      stream.current = got;
      got.getAudioTracks()[0]!.onended = turnOff; // unplugged, or permission taken back
      setState("on");
    } catch (e) {
      setState(e instanceof DOMException && e.name === "NotFoundError" ? "missing" : "refused");
    }
  }, [turnOff]);

  const stop = useCallback(() => {
    if (recorder.current?.state === "recording") recorder.current.stop();
  }, []);

  const press = useCallback(() => {
    if (recorder.current) return stop(); // the second tap
    if (!stream.current) return;
    down.current = performance.now();
    setTapped(false);
    const r = new MediaRecorder(stream.current, { mimeType: kind(), audioBitsPerSecond: BITS });
    const parts: Blob[] = [];
    const began = performance.now();
    const limit = setTimeout(stop, LONGEST);
    r.ondataavailable = (e) => parts.push(e.data);
    r.onstop = () => {
      clearTimeout(limit);
      if (recorder.current !== r) return;
      recorder.current = null;
      setState("on");
      const short = performance.now() - began < SHORT;
      setTooShort(short);
      if (!short) send.current(new Blob(parts, { type: r.mimeType }));
    };
    recorder.current = r;
    r.start();
    setTooShort(false);
    setState("recording");
  }, [stop]);

  const release = useCallback(() => {
    const held = performance.now() - down.current;
    if (!down.current) return; // already let go
    down.current = 0;
    if (held < SHORT) setTapped(true);
    else stop();
  }, [stop]);

  useEffect(() => {
    gone.current = false;
    return () => {
      gone.current = true;
      recorder.current = null; // so a recording cut off by closing the form is not sent
      stream.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  return { state, tapped, tooShort, turnOn, turnOff, press, release, cancel };
}

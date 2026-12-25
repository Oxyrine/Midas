import { useCallback, useEffect, useRef, useState } from "react";

const LONGEST = 25_000; // milliseconds. Sarvam takes 30 seconds at most
const SHORTEST = 400;
const BITS = 32_000; // a second. The server works out what a clip costs from its size, so keep this in step with CLIP_RATE

export type Mic = {
  state: "off" | "asking" | "on" | "recording" | "refused" | "missing";
  /** The last press was too short to hold any words. */
  tooShort: boolean;
  turnOn: () => Promise<void>;
  turnOff: () => void;
  start: () => void;
  /** Ends the recording and sends it. */
  stop: () => void;
};

const kind = () => ["audio/webm;codecs=opus", "audio/mp4"].find((t) => window.MediaRecorder?.isTypeSupported(t));

/** One microphone for the whole visit. onClip gets each finished recording. */
export function useRecorder(onClip: (clip: Blob) => void): Mic {
  const [state, setState] = useState<Mic["state"]>(() => (navigator.mediaDevices && kind() ? "off" : "missing"));
  const [tooShort, setTooShort] = useState(false);
  const stream = useRef<MediaStream>(null);
  const recorder = useRef<MediaRecorder>(null);
  const send = useRef(onClip);
  send.current = onClip;

  const turnOff = useCallback(() => {
    recorder.current = null; // a clip cut off here is dropped
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    setState("off");
  }, []);

  const turnOn = useCallback(async () => {
    setState("asking");
    try {
      const got = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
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

  const start = useCallback(() => {
    if (!stream.current || recorder.current?.state === "recording") return;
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
      const short = performance.now() - began < SHORTEST;
      setTooShort(short);
      if (!short) send.current(new Blob(parts, { type: r.mimeType }));
    };
    recorder.current = r;
    r.start();
    setTooShort(false);
    setState("recording");
  }, [stop]);

  useEffect(() => () => stream.current?.getTracks().forEach((t) => t.stop()), []);

  return { state, tooShort, turnOn, turnOff, start, stop };
}

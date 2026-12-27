import { useCallback, useEffect, useState } from "react";

const SAVED = "midas-muted";

export type Speaker = {
  muted: boolean;
  toggle: () => void;
  /** Plays these after whatever is still being said. Nothing waits for sound: a line that fails is skipped.
   * asked: the visitor pressed play for exactly this, so it sounds even when Midas is muted. */
  play: (urls: (string | null)[], asked?: boolean) => void;
  stop: () => void;
};

/** A tenth of a second of nothing, as a WAV file. The page's security rules allow blob: sounds but not data: ones. */
function silence() {
  const samples = 800;
  const wav = new DataView(new ArrayBuffer(44 + samples));
  const text = (at: number, s: string) => [...s].forEach((c, i) => wav.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  wav.setUint32(4, 36 + samples, true);
  text(8, "WAVEfmt ");
  wav.setUint32(16, 16, true);
  wav.setUint16(20, 1, true); // plain samples
  wav.setUint16(22, 1, true); // one channel
  wav.setUint32(24, 8000, true); // samples a second
  wav.setUint32(28, 8000, true); // bytes a second
  wav.setUint16(32, 1, true);
  wav.setUint16(34, 8, true); // bits a sample
  text(36, "data");
  wav.setUint32(40, samples, true);
  new Uint8Array(wav.buffer, 44).fill(128); // the middle, so no sound
  return URL.createObjectURL(new Blob([wav], { type: "audio/wav" }));
}

const refused = (e: unknown) => e instanceof DOMException && e.name === "NotAllowedError";

function makePlayer() {
  const audio = new Audio();
  let queue: string[] = [];
  let playing = false;
  let unlocked = false;

  function stop() {
    queue = [];
    playing = false;
    audio.pause();
  }
  function next() {
    const url = queue.shift();
    playing = url !== undefined;
    if (!url) return;
    audio.src = url;
    audio.play().catch((e) => refused(e) && stop());
  }
  audio.onended = audio.onerror = next;

  return {
    stop,
    add(urls: string[]) {
      queue.push(...urls);
      if (!playing) next();
    },
    /** iPhones only let a page speak later through an element that was started by a tap. */
    unlock() {
      if (unlocked || playing) return;
      unlocked = true;
      audio.src = silence();
      audio.play().catch((e) => {
        if (refused(e)) unlocked = false;
      });
    },
  };
}

function wasMuted() {
  try {
    return localStorage.getItem(SAVED) === "yes";
  } catch {
    return false;
  }
}

/** One player for the whole visit, so Midas never talks over itself. */
export function useSpeaker(): Speaker {
  const [player] = useState(makePlayer);
  const [muted, setMuted] = useState(wasMuted);

  useEffect(() => {
    document.addEventListener("click", player.unlock);
    return () => {
      document.removeEventListener("click", player.unlock);
      player.stop();
    };
  }, [player]);

  useEffect(() => {
    if (muted) player.stop();
    try {
      localStorage.setItem(SAVED, muted ? "yes" : "no");
    } catch {
      // private browsing: the choice lasts until the page closes
    }
  }, [muted, player]);

  const play = useCallback(
    (urls: (string | null)[], asked = false) => {
      if (!muted || asked) player.add(urls.filter((u) => u !== null));
    },
    [muted, player],
  );
  return { muted, toggle: () => setMuted(!muted), play, stop: player.stop };
}

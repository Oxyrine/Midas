/** What the server sends after every step. The page draws this and never works out an amount. */
export type Topic = "joins" | "takes" | "frees" | "payoff" | "release_fee" | "join_fee" | "release_days" | "intake_days";
export type Label = "yes" | "yes_if" | "needs_approval" | "no" | "unclear";

/** A condition a lender put on its yes, and how far it is settled. text: null when nobody said what it is. jewels: what waits for it. */
export type Condition = { loan: string; topic: Topic; text: string | null; state: "unknown" | "pending" | "said" | "written" | "refused"; jewels: string[] };

/** What a lender's paper has to settle before it can be marked as confirmed. */
export type Paper = {
  numbers: { field: "amount" | "days" | "value"; topic: Topic | "due" | "deadline" | "value"; needed: boolean }[];
  /** The jewel it must name. */
  jewel: string | null;
  condition: { text: string | null } | null;
  refusable: boolean;
};

/** How the cash was worked out, as the engine added it up. */
export type Trace = {
  loans: {
    loan: string;
    closed: boolean;
    items: { name: string; value: number; from: "entered" | "lender" }[];
    gold: number;
    limit: number;
    limit_assumed: boolean;
    may_owe: number;
    owed: number;
    short: number;
    pay: number;
  }[];
  parts: { kind: "pay" | "close" | "release_fee" | "join_fee"; loan: string; amount: number; known: boolean }[];
  assumed: { loan: string; topic: Topic | "limit" | "deadline"; value: number }[];
};

/** One plan in the "What if they say no?" preview. */
export type Side = {
  covered: number;
  of: number;
  cash: number;
  /** The jewel move with the least time to spare. assumed: nobody has given one of these figures. */
  days: { needed: number; left: number; assumed: boolean } | null;
  moves: [string, string, string][];
  close: string[];
};
/** verdict: what the no means, the most important first. next: whom to ask then. */
export type Preview = { loan: string; topic: Topic; verdict: string[]; before: Side; after: Side; next: string };

export type Loan = {
  /** The same name in the visitor's language. */
  lender: string;
  /** What its lender speaks. */
  ask_in: Language;
  /** What people call it: "bangle", or "second" when the gold would not tell it apart. */
  name: string;
  owed: number;
  payoff: number;
  limit: number;
  deadline: number;
  short: number;
  room: number;
  /** How sure this loan's part of the plan is. null: the plan does nothing for it. */
  firm: "hoped" | "condition" | "said" | "written" | null;
  items: { name: string; value: number; must_keep: boolean }[];
};

export type Waiting = { id: string; loan: string; topic: Topic; amount: number | null; quote: string; doubts: string[] };

export type Line = { who: string; to?: string; text: string; meaning?: string; language?: string; typed: boolean; /** The question in the visitor's language, when the lender speaks another. */ yours?: string; /** Midas's reply to words that were no answer. The question comes again after it. */ aside?: boolean };

export type LetterItem = {
  loan: string;
  kind: "plan" | "more_time";
  title: string;
  confirmed: boolean;
  next_topic: string | null;
  asks: Paper | null;
  /** An amount the lender wrote that the plan can't use. */
  quoted: number | null;
};

export type LetterLanguage = { code: string; name: string };

export type LetterDraft = {
  loan: string;
  kind: "plan" | "more_time";
  title: string;
  language: string;
  lang: string;
  language_name: string;
  english: string;
  translated: string | null;
  english_only: boolean;
};

/** What Midas talks in: a code from LANGUAGES in words.ts. */
export type Language = string;

/** A plan of the visitor's own, as the server wants it back. The page only keeps it. */
export type Saved = Family & {
  answers: { loan: string; topic: Topic; label: Label; condition?: string | null }[];
  numbers: { loan: string; topic: Topic; amount: number }[];
  written: { loan: string; what: string }[];
};

export type View = {
  id: string;
  /** The visitor's own loans: they ask each lender, and tell Midas the answer. */
  own: boolean;
  /** What the visitor reads and hears. Always Tamil for the sample family. */
  language: Language;
  saved: Saved | null;
  phase: "start" | "lender" | "readback" | "accept" | "pause" | "done";
  step: number;
  /** again: nothing was heard, so say it once more. */
  fallback: "again" | "type" | "buttons" | null;
  can_undo: boolean;
  speaking_to: string;
  asking: Topic | null;
  /** The words the last move came from, and what Midas took from them. Undo takes back exactly that move. */
  heard: { who: string; text: string; typed: boolean; understood: { topic: Topic; label: Label | null; amount: number | null }[] } | null;
  opening: { one_by_one: number; together: number };
  cash: number;
  loans: Record<string, Loan>;
  answers: { loan: string; topic: Topic; label: Label }[];
  plan: {
    cash_now: number;
    cash_to_fix_all: number;
    unfixed: string[];
    moves: [string, string, string][];
    pay: Record<string, number>;
    close: string[];
    join: { to: string; takes: string[]; fee: number; new_loan: number } | null;
  };
  conditions: Condition[];
  /** Answers that no longer fit, because the visitor changed a loan. */
  again: { loan: string; topic: Topic }[];
  plus: { loan: string; topic: Topic }[];
  watch: string | null;
  trace: Trace;
  /** Each yes the plan counts on that is not in writing yet. said: false while nobody has given it. */
  yeses: { loan: string; topic: Topic; said: boolean }[];
  /** "Why this plan?", once the questions are over. */
  explain: { title: string; text: string }[];
  next: { action: string; loan: string | null; topic: string | null };
  why: string;
  waiting: Waiting[];
  status: "estimate" | "waiting_for_manager" | "partly_fixed" | "ready_to_start";
  say: { to: string; language: string; text: string; meaning?: string; audio: string | null }[];
  log: Line[];
  mode: "replay" | "record" | "live";
  /** off: Midas cannot hear at all now. used_up: this rescue has no recordings left. */
  voice: "ready" | "used_up" | "off";
  letters: LetterItem[];
  letter_languages: LetterLanguage[];
  notices_left?: number;
  credits_left: number;
};

export type Family = {
  cash: number;
  language?: Language;
  /** Rupees for a gram of gold today, when the jewels come by weight. */
  rate?: number;
  /** deadline and limit: null when the visitor doesn't know, so Midas assumes one and says so. */
  loans: { owed: number; deadline: number | null; limit: number | null; ask_in?: Language; jewels: { name: string; value?: number; grams?: number; must_keep: boolean }[] }[];
};

export type NoticeFields = {
  lender: string | null;
  jewel: string | null;
  gold_value: number | null;
  owed: number | null;
  demand: number | null;
  deadline_days: number | null;
  limit: number | null;
  /** From a notice only: the words each figure was read from, and why a box needs another look. */
  lines?: Partial<Record<keyof NoticeFields, string>>;
  check?: Partial<Record<keyof NoticeFields, string>>;
};

/** gone: the call no longer exists. page: the state as it is now, when a click came too late. */
export class Refused extends Error {
  constructor(message: string, readonly gone = false, readonly page?: View) {
    super(message);
  }
}

const SPOKEN = 8_000; // milliseconds. Someone is waiting for an answer, and the buttons are quicker than a slow network

async function request(method: string, url: string, body?: object): Promise<View> {
  const clip = body instanceof Blob;
  const soon = clip ? AbortSignal.timeout(SPOKEN) : undefined; // both tries share it
  const go = () =>
    fetch(url, {
      method,
      headers: body ? { "Content-Type": clip ? body.type : "application/json" } : undefined,
      body: clip ? body : body && JSON.stringify(body),
      signal: soon ?? AbortSignal.timeout(40_000),
    });
  // One more try is harmless: the server answers a repeated turn_id with the result it already has.
  const r = await go().catch(go).catch(() => {
    if (soon?.aborted) throw new Refused("That took too long. Press the answer below, or say it again.");
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  const problem = await r.json().catch(() => ({}));
  if (clip && r.status === 400) throw new Refused("That recording was almost empty. Check that your microphone isn't muted, or press the answer below.");
  if (clip && [413, 415].includes(r.status)) throw new Refused("Midas couldn't use that recording. Press the answer below, or type it.");
  if (r.status === 404) throw new Refused("This call ended because Midas restarted.", true);
  if (r.status === 409) throw new Refused("The call had already moved on, so that click changed nothing.", false, problem.page);
  if (r.status === 429) throw new Refused("Too many calls have started from your network in the last hour. Try again later.");
  if (r.status === 422) throw new Refused("Midas can't use those details. Check each amount, and give every jewel in a loan its own name.");
  throw new Refused("Something went wrong at Midas. Nothing was changed, so you can try again.");
}

export const startCall = (start: "meena" | "judge", saved?: Saved) => request("POST", "/api/sessions", { start, saved });

export const readCall = (id: string) => request("GET", `/api/sessions/${encodeURIComponent(id)}`);

export const change = (view: View, path: string, body: object = {}, method = "POST") =>
  request(method, `/api/sessions/${view.id}${path}`, { turn_id: crypto.randomUUID(), step: view.step, ...body });

/** One recording, spoken by whoever the call is waiting for. */
export const speak = (view: View, clip: Blob) =>
  request("POST", `/api/sessions/${view.id}/turn?${new URLSearchParams({ turn_id: crypto.randomUUID(), step: String(view.step) })}`, clip);

/** Draft a written confirmation letter for one lender. Never changes the call. */
export async function fetchLetter(view: View, loan: string, language = "ta-IN"): Promise<LetterDraft> {
  const r = await fetch(`/api/sessions/${view.id}/letter`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ loan, language }),
    signal: AbortSignal.timeout(30_000),
  }).catch(() => {
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  if (r.status === 404) throw new Refused("This call ended because Midas restarted. Press Start over to begin again.");
  if (r.status === 409) throw new Refused("Finish the calls before drafting letters.");
  throw new Refused("Could not load that letter. Try again.");
}

/** What a lender's no would change. Never changes the call. */
export async function whatIf(view: View, loan: string, topic: Topic): Promise<Preview> {
  const r = await fetch(`/api/sessions/${view.id}/what-if`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ loan, topic }),
    signal: AbortSignal.timeout(30_000),
  }).catch(() => {
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  throw new Refused(r.status === 404 ? "This call ended because Midas restarted. Reload the page to open your plan again." : "Midas could not work that out. Your plan has not changed, so you can try again.");
}

/** The demo family's letter to lender A, to read before any call. */
export async function fetchSampleLetter(language: string): Promise<LetterDraft> {
  const r = await fetch(`/api/sample-letter?${new URLSearchParams({ language })}`, { signal: AbortSignal.timeout(30_000) }).catch(() => null);
  if (!r?.ok) throw new Refused("Could not load that letter. Check your internet, then pick the language again.");
  return r.json();
}

/** Read the built-in made-up notice. Never changes the call. */
export async function readSampleNotice(view: View): Promise<NoticeFields> {
  const r = await fetch(`/api/sessions/${view.id}/notice/sample`, {
    method: "POST",
    signal: AbortSignal.timeout(40_000),
  }).catch(() => {
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  if (r.status === 404) throw new Refused("This call ended because Midas restarted.", true);
  throw new Refused("Midas could not read the sample notice. Type the figures instead.");
}

/** One loan described aloud. Never changes the call. heard: the words the figures came from. */
export async function describeLoan(view: View, clip: Blob): Promise<NoticeFields & { heard: string; voice: View["voice"] }> {
  const r = await fetch(`/api/sessions/${view.id}/loan/spoken`, {
    method: "POST",
    headers: { "Content-Type": clip.type },
    body: clip,
    signal: AbortSignal.timeout(45_000),
  }).catch(() => {
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  if (r.status === 400) throw new Refused("That recording was almost empty. Check that your microphone isn't muted.");
  if (r.status === 404) throw new Refused("This call ended because Midas restarted.", true);
  if (r.status === 422) throw new Refused("Midas did not hear a loan in that. Say what is pledged and what is owed, or type the figures.");
  if (r.status === 429) throw new Refused("This rescue has used all its recordings. Type the figures instead.");
  throw new Refused("Midas could not use that recording. Type the figures instead.");
}

/** Upload a shrunk made-up notice image. Never changes the call. */
export async function uploadNotice(view: View, image: Blob, madeUp: boolean): Promise<NoticeFields & { notices_left: number }> {
  const q = new URLSearchParams({ made_up: madeUp ? "true" : "false" });
  const r = await fetch(`/api/sessions/${view.id}/notice?${q}`, {
    method: "POST",
    headers: { "Content-Type": image.type },
    body: image,
    signal: AbortSignal.timeout(65_000),
  }).catch(() => {
    throw new Refused("No connection to Midas. Check your internet, then try again.");
  });
  if (r.ok) return r.json();
  if (r.status === 400) throw new Refused("Tick the box first: no personal details may be seen in the photo.");
  if (r.status === 404) throw new Refused("This call ended because Midas restarted.", true);
  if (r.status === 413) throw new Refused("That image is too large to upload.");
  if (r.status === 415) throw new Refused("Only PNG, JPEG or WebP images can be read.");
  if (r.status === 429) throw new Refused("Only two notices can be read in one rescue.");
  throw new Refused("Midas could not read that notice. Type the figures instead.");
}

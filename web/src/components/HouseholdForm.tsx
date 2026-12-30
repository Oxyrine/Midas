import { useEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import type { Send } from "../App";
import { describeLoan, readSampleNotice, uploadNotice, type Family, type Language, type NoticeFields, type View } from "../api";
import { shrinkNoticeImage } from "../noticeImage";
import { keptPlan } from "../plan";
import { useRecorder } from "../useRecorder";
import { ENGLISH } from "../screen";
import { htmlLang, LANGUAGES, rupees } from "../words";
import Talk from "./Talk";
import Midas from "./Midas";

type Jewel = { name: string; value: string; grams: string; must_keep: boolean };
type Fields = NoticeFields & { heard?: string };
/** read: what Midas filled in, and what the visitor had typed there before. */
type Loan = { owed: string; deadline: string; limit: string; ask_in: Language; jewels: Jewel[]; read?: { data: Fields; was: Loan } };
type Box = "jewel" | "gold_value" | "owed" | "deadline_days" | "limit";

const MOST = 10_000_000;
const PLACE = ["First", "Second", "Third"];
const noJewel: Jewel = { name: "", value: "", grams: "", must_keep: false };
const noLoan: Loan = { owed: "", deadline: "", limit: "", ask_in: "hi-IN", jewels: [noJewel] };
const NEEDED: [Box, string][] = [["jewel", "the gold"], ["gold_value", "its value"], ["owed", "what you owe"]];
/** The first of the browser's languages that Midas talks in. */
const usual = () => navigator.languages.map((x) => LANGUAGES.find(([code]) => htmlLang(code) === x.split("-")[0])?.[0]).find((code) => code) ?? "en-IN";
const listed = (words: string[]) => new Intl.ListFormat("en-GB").format(words);
const numStr = (n: number | null) => (n === null ? "" : String(n));
const boxes = (loan: Loan): Record<Box, string> => ({
  jewel: loan.jewels[0]!.name, gold_value: loan.jewels[0]!.value, owed: loan.owed, deadline_days: loan.deadline, limit: loan.limit,
});

export default function HouseholdForm({ view, busy, send, done }: { view: View; busy: boolean; send: Send; done: () => void }) {
  // the sample family's figures are nobody's business here: a new plan starts empty
  const [cash, setCash] = useState(view.own ? String(view.cash) : "");
  const [know, setKnow] = useState<"value" | "weight">("value");
  const [rate, setRate] = useState("");
  const [language, setLanguage] = useState<Language>(() => view.saved?.language ?? usual());
  const [loans, setLoans] = useState<Loan[]>(() =>
    !view.saved ? [noLoan] : view.saved.loans.map((l) => ({
      owed: String(l.owed),
      deadline: numStr(l.deadline), // empty when Midas assumed it
      limit: numStr(l.limit),
      ask_in: l.ask_in ?? "hi-IN",
      jewels: l.jewels.map((j) => ({ name: j.name, value: String(j.value), grams: "", must_keep: j.must_keep })),
    })),
  );
  const [target, setTarget] = useState(0);
  const [reading, setReading] = useState(false);
  const [madeUp, setMadeUp] = useState(false);
  const [noticesLeft, setNoticesLeft] = useState<number>(view.notices_left ?? 2);
  const [noticeError, setNoticeError] = useState("");
  const [voice, setVoice] = useState(view.voice);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    title.current?.focus(); // the button that opened this form is gone
    window.scrollTo(0, 0);
  }, []);

  const safeTarget = Math.min(target, Math.max(0, loans.length - 1));
  const setLoan = (i: number, part: Partial<Loan>) => setLoans(loans.map((l, k) => (k === i ? { ...l, ...part } : l)));
  const setJewel = (i: number, n: number, part: Partial<Jewel>) =>
    setLoan(i, { jewels: loans[i]!.jewels.map((j, k) => (k === n ? { ...j, ...part } : j)) });

  /** The loans after it move up a place, and so does the choice of which to fill. */
  function removeLoan(i: number) {
    mic.cancel(); // it was describing a loan by its old place
    setLoans(loans.filter((_, k) => k !== i));
    setTarget(target > i ? target - 1 : target);
  }

  /** What Midas read goes in. What it did not find stays as the visitor typed it, and so do the loan's other jewels. */
  function fill(index: number, data: Fields) {
    setLoans((prev) =>
      prev.map((loan, i) => {
        if (i !== index) return loan;
        const [first = noJewel, ...rest] = loan.jewels;
        const { read: _, ...was } = loan;
        return {
          owed: numStr(data.owed) || loan.owed,
          deadline: numStr(data.deadline_days) || loan.deadline,
          limit: numStr(data.limit) || loan.limit,
          ask_in: loan.ask_in,
          jewels: [{ ...first, name: data.jewel ?? first.name, value: numStr(data.gold_value) || first.value }, ...rest],
          read: { data, was },
        };
      }),
    );
    if (data.gold_value !== null) setKnow("value");
  }

  function failed(e: unknown, otherwise: string) {
    const typed = loans.some((l) => l.owed || l.jewels.some((j) => j.name || j.value || j.grams));
    setNoticeError((e instanceof Error ? e.message : otherwise) + (typed ? " Your entered figures are still here." : ""));
  }

  async function trySample() {
    setReading(true);
    setNoticeError("");
    try {
      const data = await readSampleNotice(view);
      fill(safeTarget, data);
    } catch (e) {
      failed(e, "Midas could not read the sample notice. Type the figures instead.");
    } finally {
      setReading(false);
    }
  }

  async function onUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!madeUp) {
      setNoticeError("Tick the box first: no personal details may be seen in the photo.");
      return;
    }
    setReading(true);
    setNoticeError("");
    try {
      const shrunk = await shrinkNoticeImage(file);
      const data = await uploadNotice(view, shrunk, madeUp);
      setNoticesLeft(data.notices_left);
      fill(safeTarget, data);
    } catch (err) {
      failed(err, "Midas could not read that notice. Type the figures instead.");
    } finally {
      setReading(false);
    }
  }

  async function onDescribed(clip: Blob) {
    setReading(true);
    setNoticeError("");
    try {
      const data = await describeLoan(view, clip);
      setVoice(data.voice);
      fill(safeTarget, data);
    } catch (err) {
      failed(err, "Midas could not use that recording. Type the figures instead.");
    } finally {
      setReading(false);
    }
  }
  const mic = useRecorder((clip) => void onDescribed(clip));

  const byWeight = know === "weight";
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: Family & { own: true } = {
      own: true,
      cash: Number(cash),
      language,
      rate: byWeight ? Number(rate) : undefined,
      loans: loans.map((l) => ({
        owed: Number(l.owed),
        deadline: l.deadline === "" ? null : Number(l.deadline),
        limit: l.limit ? Number(l.limit) : null,
        ask_in: l.ask_in,
        jewels: l.jewels.map((j) => ({ name: j.name.trim(), must_keep: j.must_keep, ...(byWeight ? { grams: Number(j.grams) } : { value: Number(j.value) }) })),
      })),
    };
    if (await send("/household", body, "PUT")) done();
  }

  /** Where a box's figure came from. Shown only in a loan that Midas has filled in. */
  function origin(loan: Loan, box: Box | null, value: string) {
    if (!loan.read) return null;
    const { data } = loan.read;
    const asRead = box !== null && data[box] !== null && String(data[box]) === value;
    const words = !value ? (box === "deadline_days" || box === "limit" ? "Assumed" : "Needs review")
      : !asRead ? "Entered by you"
      : data.check?.[box] ? "Needs review"
      : data.heard ? "Midas heard this" : "Read from the notice";
    return <span className={words === "Needs review" ? "origin review" : "origin"}>{words}</span>;
  }
  /** Under a box: the notice's own words, why to look again, and what was typed there before. */
  function source(loan: Loan, box: Box) {
    if (!loan.read) return null;
    const { data, was } = loan.read;
    const value = boxes(loan)[box];
    const asRead = data[box] !== null && String(data[box]) === value;
    const before = boxes(was)[box];
    const notes = [
      asRead && data.lines?.[box] && `The notice says “${data.lines[box]}”.`,
      (asRead || !value) && data.check?.[box],
      asRead && before && before !== value && `You had typed ${box === "owed" || box === "gold_value" ? rupees(Number(before)) : before}.`,
    ].filter(Boolean);
    return notes.length > 0 && <p className="source">{notes.join(" ")}</p>;
  }
  const missing = (loan: Loan) => NEEDED.filter(([box]) => !boxes(loan)[box]).map(([, name]) => name);
  const number = (label: string, value: string, set: (v: string) => void, min: number, max: number, required = true, from: ReactNode = null) => (
    <label>
      {label} {from}
      <input type="number" inputMode="numeric" min={min} max={max} step={1} required={required} value={value} onChange={(e) => set(e.target.value)} />
    </label>
  );

  return (
    <main id="main">
      <form className="household" onSubmit={submit}>
        <header>
          <h1 ref={title} tabIndex={-1}>
            Your gold loans
          </h1>
          <Midas mood="listen">Rough figures are fine, and you can change them later. I need amounts only, so leave out names, phone numbers and loan numbers.</Midas>
          <a className="to-fill" href="#fill-title">Let Midas fill it in from a notice{voice !== "off" && " or your voice"}</a>
          {view.own && view.answers.length > 0 && <p className="small">If you change what you owe or the gold in a loan, the answers that no longer fit must be asked again, and Midas lists them. All others stay.</p>}
          {!view.own && keptPlan() && <p className="small">These loans will take the place of your saved plan.</p>}
        </header>

        <div className="editor">
          <div className="yours">
            <Speaks label="Your language" value={language} set={setLanguage} />
            <p className="small">Midas talks to you in this language, and asks each lender in theirs. The plan itself is in English. Only the Tamil has been checked by someone who speaks it, so the English stays under what Midas says.</p>
          </div>

          <fieldset className="choices">
            <legend>What do you know about the gold?</legend>
            <div className="row">
              {(["value", "weight"] as const).map((x) => (
                <label className="check" key={x}>
                  <input type="radio" name="know" checked={know === x} onChange={() => setKnow(x)} />
                  {x === "value" ? "Its value in rupees" : "Its weight in grams"}
                </label>
              ))}
            </div>
            {byWeight && (
              <div className="rate">
                {number("Gold rate today, for 1 gram", rate, setRate, 1, 100_000)}
                <p className="small">Use the 22 carat rate. A jeweller can tell you, or search for “gold rate today”.</p>
              </div>
            )}
          </fieldset>

          {loans.map((loan, i) => (
            <fieldset key={i} className="white">
              <legend>{PLACE[i]} loan</legend>
              {loan.read && (
                <p className="check-numbers" role="status">
                  <strong>Check every number.</strong>
                  {loan.read.data.heard ? ` Midas heard: “${loan.read.data.heard}”` : ""}
                  {loan.read.data.lender ? ` Read from ${loan.read.data.lender}.` : ""}
                  {loan.read.data.demand !== null ? ` It asks for ${rupees(loan.read.data.demand)} now.` : ""}
                  {loan.read.data.check?.demand ? ` ${loan.read.data.check.demand}` : ""}
                  {missing(loan).length > 0 && ` It did not find ${listed(missing(loan))}, so please type that in.`}
                </p>
              )}
              {loan.jewels.map((j, n) => (
                <div className="fields jewels" key={n}>
                  <label>
                    Gold you pledged {origin(loan, n === 0 ? "jewel" : null, j.name)}
                    <input required maxLength={30} list="jewels" placeholder="Bangle, chain, ring" value={j.name} onChange={(e) => setJewel(i, n, { name: e.target.value })} />
                  </label>
                  {byWeight ? (
                    <label>
                      Weight in grams
                      <input type="number" inputMode="decimal" min={0.01} max={1000} step={0.01} required value={j.grams} onChange={(e) => setJewel(i, n, { grams: e.target.value })} />
                    </label>
                  ) : (
                    <div>
                      {number("Its value today, ₹", j.value, (value) => setJewel(i, n, { value }), 1, MOST, true, origin(loan, n === 0 ? "gold_value" : null, j.value))}
                      {n === 0 && source(loan, "gold_value")}
                    </div>
                  )}
                  <div className="row">
                    <label className="check">
                      <input type="checkbox" checked={j.must_keep} onChange={(e) => setJewel(i, n, { must_keep: e.target.checked })} />
                      Don't risk this one
                    </label>
                    {loan.jewels.length > 1 && (
                      <button type="button" className="plain" onClick={() => setLoan(i, { jewels: loan.jewels.filter((_, k) => k !== n) })}>
                        Remove<span className="hidden"> {j.name || "this jewel"}</span>
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {loan.jewels.length < 3 && (
                <button type="button" className="plain add" onClick={() => setLoan(i, { jewels: [...loan.jewels, noJewel] })}>
                  Add more gold to this loan
                </button>
              )}
              <div className="fields">
                <div>
                  {number("What you still owe, ₹", loan.owed, (owed) => setLoan(i, { owed }), 1, MOST, true, origin(loan, "owed", loan.owed))}
                  {source(loan, "owed")}
                </div>
                <div>
                  {number("Working days left to pay", loan.deadline, (deadline) => setLoan(i, { deadline }), 0, 365, false, origin(loan, "deadline_days", loan.deadline))}
                  {source(loan, "deadline_days")}
                </div>
              </div>
              <p className="small">Leave the days empty if you don't know. Midas then assumes 14, and says so on your plan.</p>
              <Speaks label="This lender speaks" value={loan.ask_in} set={(ask_in) => setLoan(i, { ask_in })} />
              <div className="row between">
                <details open={loan.read && loan.read.data.limit !== null ? true : undefined}>
                  <summary>My lender's limit is different</summary>
                  {number("Limit, % of the gold's value", loan.limit, (limit) => setLoan(i, { limit }), 1, 85, false, origin(loan, "limit", loan.limit))}
                  {source(loan, "limit")}
                  <p className="small">A loan may be up to 85% of the gold's value if you owe ₹2,50,000 or less in total, 80% up to ₹5,00,000, and 75% above that. Midas uses this unless you change it.</p>
                </details>
                {loans.length > 1 && (
                  <button type="button" className="plain" disabled={reading} onClick={() => removeLoan(i)}>
                    Remove this loan
                  </button>
                )}
              </div>
            </fieldset>
          ))}
          <datalist id="jewels">
            {["Bangle", "Chain", "Necklace", "Ring", "Earring"].map((x) => (
              <option key={x} value={x} />
            ))}
          </datalist>
          {loans.length < 3 && (
            <button type="button" className="big" onClick={() => setLoans([...loans, { ...noLoan, ask_in: loans.at(-1)!.ask_in }])}>
              Add another loan
            </button>
          )}
          <div className="fields last">
            {number("Cash you can pay now, ₹", cash, setCash, 0, MOST)}
          </div>
          <p className="small">This browser keeps your plan until you delete it. Anyone who uses this phone can open it.</p>
          <div className="row">
            <button className="main big" disabled={busy || reading}>
              See what I need to pay
            </button>
            <button type="button" className="plain big" onClick={done}>
              Go back
            </button>
          </div>
        </div>

        <section className="fill" aria-labelledby="fill-title">
          <h2 id="fill-title">Let Midas fill a loan in</h2>
          {loans.length > 1 && (
            <label>
              Loan to fill
              <select value={safeTarget} onChange={(e) => setTarget(Number(e.target.value))}>
                {loans.map((_, i) => (
                  <option key={i} value={i}>
                    {PLACE[i]} loan
                  </option>
                ))}
              </select>
            </label>
          )}
          {noticeError && (
            <p className="alert" role="alert">
              {noticeError}
            </p>
          )}

          {voice !== "off" && (
            <>
              <h3>Describe the loan aloud</h3>
              <p className="small">Say what is pledged, what the gold is worth, what you owe and the working days left, in any of the languages above. Your words go to Sarvam to be read.</p>
              <Talk voice={voice} mic={mic} busy={busy || reading} t={ENGLISH} hold="Hold or tap to describe the loan" />
              {(mic.state === "on" || mic.state === "recording") && (
                <button type="button" onClick={mic.turnOff}>
                  Turn off mic
                </button>
              )}
            </>
          )}

          <h3>Take it from the lender's notice</h3>
          <p className="small">
            The photo goes to Sarvam to be read, and Sarvam keeps it for 45 days. Cover every name, address, phone number and loan number first.
          </p>
          <label className="check">
            <input type="checkbox" checked={madeUp} onChange={(e) => setMadeUp(e.target.checked)} />
            No personal details can be seen in my photo
          </label>
          <label>
            Photo of the notice (PNG, JPEG or WebP)
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={busy || reading || !madeUp || noticesLeft <= 0}
              onChange={(e) => void onUpload(e)}
            />
          </label>
          <p className="small">{noticesLeft === 1 ? "1 photo left" : `${noticesLeft} photos left`}.</p>
          <div className="sample">
            <a href="/api/sample-notice.png" target="_blank" rel="noreferrer">
              <img src="/api/sample-notice.png" alt="The sample notice, opened full size in a new tab" width="96" height="128" />
            </a>
            <button type="button" disabled={busy || reading} onClick={trySample}>
              {reading ? "Reading" : "Try it with a sample notice"}
            </button>
          </div>
        </section>
      </form>
    </main>
  );
}

/** Languages in their own letters first, because that is the one word everybody can find. */
function Speaks({ label, value, set }: { label: string; value: Language; set: (code: Language) => void }) {
  return (
    <label className="speaks-in">
      {label}
      <select value={value} onChange={(e) => set(e.target.value)}>
        {LANGUAGES.map(([code, own, english]) => (
          <option key={code} value={code} lang={htmlLang(code)}>
            {own === english ? own : `${own} (${english})`}
          </option>
        ))}
      </select>
    </label>
  );
}

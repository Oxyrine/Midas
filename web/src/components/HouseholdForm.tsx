import { useEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import type { Send } from "../App";
import { describeLoan, readSampleNotice, uploadNotice, type AskIn, type Family, type NoticeFields, type View } from "../api";
import { shrinkNoticeImage } from "../noticeImage";
import { keptPlan } from "../plan";
import { useRecorder } from "../useRecorder";
import { rupees } from "../words";
import Talk from "./Talk";
import Midas from "./Midas";

type Jewel = { name: string; value: string; grams: string; must_keep: boolean };
type Loan = { owed: string; deadline: string; limit: string; jewels: Jewel[] };

const MOST = 10_000_000;
const PLACE = ["First", "Second", "Third"];
const noJewel: Jewel = { name: "", value: "", grams: "", must_keep: false };
const noLoan: Loan = { owed: "", deadline: "", limit: "", jewels: [noJewel] };
const NEEDED: [keyof NoticeFields, string][] = [["jewel", "the gold"], ["gold_value", "its value"], ["owed", "what you owe"]];
const listed = (words: string[]) => new Intl.ListFormat("en-GB").format(words);
const numStr = (n: number | null) => (n === null ? "" : String(n));

export default function HouseholdForm({ view, busy, send, done }: { view: View; busy: boolean; send: Send; done: () => void }) {
  // the sample family's figures are nobody's business here: a new plan starts empty
  const [cash, setCash] = useState(view.own ? String(view.cash) : "");
  const [know, setKnow] = useState<"value" | "weight">("value");
  const [rate, setRate] = useState("");
  const [askIn, setAskIn] = useState<AskIn>(view.saved?.ask_in ?? "hi-IN");
  const [loans, setLoans] = useState<Loan[]>(() =>
    !view.saved ? [noLoan] : view.saved.loans.map((l) => ({
      owed: String(l.owed),
      deadline: numStr(l.deadline), // empty when Midas assumed it
      limit: numStr(l.limit),
      jewels: l.jewels.map((j) => ({ name: j.name, value: String(j.value), grams: "", must_keep: j.must_keep })),
    })),
  );
  const [target, setTarget] = useState(0);
  const [reading, setReading] = useState(false);
  const [madeUp, setMadeUp] = useState(false);
  const [noticesLeft, setNoticesLeft] = useState<number>(view.notices_left ?? 2);
  const [noticeError, setNoticeError] = useState("");
  const [checked, setChecked] = useState<{ index: number; lender: string | null; demand: number | null; heard?: string; data: NoticeFields; missing: string[] } | null>(null);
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

  /** The loans after it move up a place, and so do the note to check one and the choice of which to fill. */
  function removeLoan(i: number) {
    mic.cancel(); // it was describing a loan by its old place
    setLoans(loans.filter((_, k) => k !== i));
    setTarget(target > i ? target - 1 : target);
    setChecked(!checked || checked.index === i ? null : checked.index > i ? { ...checked, index: checked.index - 1 } : checked);
  }

  function applyNotice(index: number, data: NoticeFields & { heard?: string }) {
    setLoans((prev) =>
      prev.map((loan, i) => {
        if (i !== index) return loan;
        const first = loan.jewels[0] ?? noJewel;
        const nextFirst: Jewel = {
          name: data.jewel ?? "",
          value: numStr(data.gold_value),
          grams: "",
          must_keep: first.must_keep,
        };
        return {
          owed: numStr(data.owed),
          deadline: numStr(data.deadline_days),
          limit: numStr(data.limit),
          jewels: [nextFirst],
        };
      }),
    );
    if (data.gold_value !== null) setKnow("value");
    setChecked({ index, lender: data.lender, demand: data.demand, heard: data.heard,
      data, missing: NEEDED.filter(([k]) => data[k] === null).map(([, name]) => name),
    });
  }

  async function trySample() {
    setReading(true);
    setNoticeError("");
    try {
      const data = await readSampleNotice(view);
      applyNotice(safeTarget, data);
    } catch (e) {
      setNoticeError(e instanceof Error ? e.message : "Midas could not read the sample notice. Type the figures instead.");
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
      applyNotice(safeTarget, data);
    } catch (err) {
      setNoticeError(err instanceof Error ? err.message : "Midas could not read that notice. Type the figures instead.");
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
      applyNotice(safeTarget, data);
    } catch (err) {
      setNoticeError(err instanceof Error ? err.message : "Midas could not use that recording. Type the figures instead.");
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
      ask_in: askIn,
      rate: byWeight ? Number(rate) : undefined,
      loans: loans.map((l) => ({
        owed: Number(l.owed),
        deadline: l.deadline === "" ? null : Number(l.deadline),
        limit: l.limit ? Number(l.limit) : null,
        jewels: l.jewels.map((j) => ({ name: j.name.trim(), must_keep: j.must_keep, ...(byWeight ? { grams: Number(j.grams) } : { value: Number(j.value) }) })),
      })),
    };
    if (await send("/household", body, "PUT")) done();
  }

  /** Beside a value Midas read and nobody has changed since. */
  const origin = (i: number, field: keyof NoticeFields, value: string) =>
    checked?.index === i && checked.data[field] !== null && String(checked.data[field]) === value && (
      <span className="origin">{checked.heard ? "Midas heard this" : "Read from the notice"}</span>
    );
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
              {checked && checked.index === i && (
                <p className="check-numbers" role="status">
                  <strong>Check every number.</strong>
                  {checked.heard ? ` Midas heard: “${checked.heard}”` : ""}
                  {checked.lender ? ` Read from ${checked.lender}.` : ""}
                  {checked.demand !== null ? ` It asks for ${rupees(checked.demand)} now.` : ""}
                  {checked.missing.length > 0 && ` It did not find ${listed(checked.missing)}, so please type that in.`}
                </p>
              )}
              {loan.jewels.map((j, n) => (
                <div className="fields jewels" key={n}>
                  <label>
                    Gold you pledged {n === 0 && origin(i, "jewel", j.name)}
                    <input required maxLength={30} list="jewels" placeholder="Bangle, chain, ring" value={j.name} onChange={(e) => setJewel(i, n, { name: e.target.value })} />
                  </label>
                  {byWeight ? (
                    <label>
                      Weight in grams
                      <input type="number" inputMode="decimal" min={0.01} max={1000} step={0.01} required value={j.grams} onChange={(e) => setJewel(i, n, { grams: e.target.value })} />
                    </label>
                  ) : (
                    number("Its value today, ₹", j.value, (value) => setJewel(i, n, { value }), 1, MOST, true, n === 0 && origin(i, "gold_value", j.value))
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
                {number("What you still owe, ₹", loan.owed, (owed) => setLoan(i, { owed }), 1, MOST, true, origin(i, "owed", loan.owed))}
                {number("Working days left to pay", loan.deadline, (deadline) => setLoan(i, { deadline }), 0, 365, false, origin(i, "deadline_days", loan.deadline))}
              </div>
              <p className="small">Leave the days empty if you don't know. Midas then assumes 14, and says so on your plan.</p>
              <div className="row between">
                <details open={checked?.index === i && checked.data.limit !== null ? true : undefined}>
                  <summary>My lender's limit is different</summary>
                  {number("Limit, % of the gold's value", loan.limit, (limit) => setLoan(i, { limit }), 1, 85, false, origin(i, "limit", loan.limit))}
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
            <button type="button" className="big" onClick={() => setLoans([...loans, noLoan])}>
              Add another loan
            </button>
          )}
          <div className="fields last">
            {number("Cash you can pay now, ₹", cash, setCash, 0, MOST)}
            <fieldset className="choices">
              <legend>Language for the questions</legend>
              <div className="row">
                {(["hi-IN", "ta-IN"] as const).map((x) => (
                  <label className="check" key={x}>
                    <input type="radio" name="ask" checked={askIn === x} onChange={() => setAskIn(x)} />
                    {x === "hi-IN" ? "Hindi" : "Tamil"}
                  </label>
                ))}
              </div>
            </fieldset>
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
              <p className="small">Say what is pledged, what the gold is worth, what you owe and the working days left, in Tamil, Hindi or English. Your words go to Sarvam to be read.</p>
              <Talk voice={voice} mic={mic} busy={busy || reading} to="describe the loan" />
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

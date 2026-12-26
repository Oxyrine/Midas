import { useState, type ChangeEvent, type FormEvent } from "react";
import type { Send } from "../App";
import { describeLoan, readSampleNotice, uploadNotice, type Household, type NoticeFields, type View } from "../api";
import { shrinkNoticeImage } from "../noticeImage";
import { useRecorder } from "../useRecorder";
import { rupees } from "../words";
import { UploadIcon } from "./Icons";
import Talk from "./Talk";

type Jewel = { name: string; value: string; must_keep: boolean };
type Loan = { owed: string; deadline: string; limit: string; jewels: Jewel[] };

const MOST = 10_000_000;
const noJewel: Jewel = { name: "", value: "", must_keep: false };
const noLoan: Loan = { owed: "", deadline: "14", limit: "", jewels: [noJewel] };
const numStr = (n: number | null) => (n === null ? "" : String(n));

export default function HouseholdForm({ view, busy, send, done }: { view: View; busy: boolean; send: Send; done: () => void }) {
  const [cash, setCash] = useState(String(view.cash));
  const [loans, setLoans] = useState<Loan[]>(() =>
    Object.values(view.loans).map((l) => ({
      owed: String(l.owed),
      deadline: String(l.deadline),
      limit: String(l.limit),
      jewels: l.items.map((j) => ({ name: j.name, value: String(j.value), must_keep: j.must_keep })),
    })),
  );
  const [target, setTarget] = useState(0);
  const [reading, setReading] = useState(false);
  const [madeUp, setMadeUp] = useState(false);
  const [noticesLeft, setNoticesLeft] = useState<number>(view.notices_left ?? 2);
  const [noticeError, setNoticeError] = useState("");
  const [checked, setChecked] = useState<{ index: number; lender: string | null; demand: number | null; heard?: string } | null>(null);
  const [voice, setVoice] = useState(view.voice);

  const safeTarget = Math.min(target, Math.max(0, loans.length - 1));
  const setLoan = (i: number, part: Partial<Loan>) => setLoans(loans.map((l, k) => (k === i ? { ...l, ...part } : l)));
  const setJewel = (i: number, n: number, part: Partial<Jewel>) =>
    setLoan(i, { jewels: loans[i]!.jewels.map((j, k) => (k === n ? { ...j, ...part } : j)) });

  function applyNotice(index: number, data: NoticeFields & { heard?: string }) {
    setLoans((prev) =>
      prev.map((loan, i) => {
        if (i !== index) return loan;
        const first = loan.jewels[0] ?? noJewel;
        const nextFirst: Jewel = {
          name: data.jewel ?? "",
          value: numStr(data.gold_value),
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
    setChecked({ index, lender: data.lender, demand: data.demand, heard: data.heard });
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
      setNoticeError("Tick the box to confirm this is a made-up notice.");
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

  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: Household = {
      cash: Number(cash),
      loans: loans.map((l) => ({
        owed: Number(l.owed),
        deadline: Number(l.deadline),
        limit: l.limit ? Number(l.limit) : null,
        jewels: l.jewels.map((j) => ({ name: j.name.trim(), value: Number(j.value), must_keep: j.must_keep })),
      })),
    };
    if (await send("/household", body, "PUT")) done();
  }

  const number = (label: string, value: string, set: (v: string) => void, min: number, max: number, required = true) => (
    <label>
      {label}
      <input type="number" inputMode="numeric" min={min} max={max} step={1} required={required} value={value} onChange={(e) => set(e.target.value)} />
    </label>
  );

  return (
    <form className="household" onSubmit={submit}>
      <h2>Change the loans</h2>
      <p>Amounts are in whole rupees. Leave the limit empty to use the usual one for the family's total.</p>

      <section className="notice-box" aria-labelledby="notice-title">
        <div className="notice-preview">
          <a className="notice-thumb" href="/api/sample-notice.png" target="_blank" rel="noreferrer">
            <img src="/api/sample-notice.png" alt="Sample lender notice" width="120" height="160" />
            <span>View sample notice</span>
          </a>
        </div>
        <div className="notice-controls">
          <h3 id="notice-title">Fill a loan from a notice</h3>
          <div className="fields">
            <label>
              Loan to fill
              <select value={safeTarget} onChange={(e) => setTarget(Number(e.target.value))}>
                {loans.map((_, i) => (
                  <option key={i} value={i}>
                    Loan {"ABC"[i]}
                  </option>
                ))}
              </select>
            </label>
            <button type="button" disabled={busy || reading} onClick={trySample}>
              {reading ? "Reading notice" : "Try the sample notice"}
            </button>
          </div>
          <div className="notice-divider" />
          <label className="check notice-check">
            <input type="checkbox" checked={madeUp} onChange={(e) => setMadeUp(e.target.checked)} />
            This is a made-up notice
          </label>
          <p className="notice-note">
            Photos are shrunk in your browser to remove location data. Document AI keeps uploaded files for 45 days.
            {" "}{noticesLeft === 1 ? "1 upload left" : `${noticesLeft} uploads left`} in this rescue.
          </p>
          <label className="notice-upload">
            <span className="notice-upload-label">
              <UploadIcon />
              <span>Upload your own made-up notice (PNG, JPEG or WebP)</span>
            </span>
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp"
              disabled={busy || reading || !madeUp || noticesLeft <= 0}
              onChange={(e) => void onUpload(e)}
            />
          </label>
          {voice !== "off" && (
            <>
              <div className="notice-divider" />
              <h3>Or describe the loan aloud</h3>
              <p className="notice-note">Say what is pledged, what the gold is worth, what is owed and the working days left, in Tamil, Hindi or English.</p>
              <Talk voice={voice} mic={mic} busy={busy || reading} to={`describe loan ${"ABC"[safeTarget]}`} />
            </>
          )}
          {noticeError && (
            <p className="doubt" role="alert">
              {noticeError}
            </p>
          )}
        </div>
      </section>

      {number("Cash the family has", cash, setCash, 0, MOST)}
      <div className="loans-editor">
        {loans.map((loan, i) => (
          <fieldset key={i}>
          <legend>Loan {"ABC"[i]}</legend>
          {checked && checked.index === i && (
            <p className="check-numbers" role="status">
              <strong>Check every number.</strong>
              {checked.heard ? ` Midas heard: “${checked.heard}”` : ""}
              {checked.lender ? ` Read from ${checked.lender}.` : ""}
              {checked.demand !== null ? ` Demand on notice: ${rupees(checked.demand)}.` : ""}
              {" "}Nothing changes until you press Use these loans.
            </p>
          )}
          <div className="fields">
            {number("Owed", loan.owed, (owed) => setLoan(i, { owed }), 1, MOST)}
            {number("Working days left", loan.deadline, (deadline) => setLoan(i, { deadline }), 0, 365)}
            {number("Limit, % of gold value", loan.limit, (limit) => setLoan(i, { limit }), 1, 85, false)}
          </div>
          {loan.jewels.map((j, n) => (
            <div className="fields" key={n}>
              <label>
                Jewel
                <input required maxLength={30} value={j.name} onChange={(e) => setJewel(i, n, { name: e.target.value })} />
              </label>
              {number("Gold value", j.value, (value) => setJewel(i, n, { value }), 1, MOST)}
              <label className="check">
                <input type="checkbox" checked={j.must_keep} onChange={(e) => setJewel(i, n, { must_keep: e.target.checked })} />
                Must keep
              </label>
              {loan.jewels.length > 1 && (
                <button type="button" onClick={() => setLoan(i, { jewels: loan.jewels.filter((_, k) => k !== n) })}>
                  Remove<span className="hidden"> {j.name || "this jewel"}</span>
                </button>
              )}
            </div>
          ))}
          <div className="row">
            {loan.jewels.length < 3 && (
              <button type="button" onClick={() => setLoan(i, { jewels: [...loan.jewels, noJewel] })}>
                Add a jewel
              </button>
            )}
            {loans.length > 1 && (
              <button type="button" onClick={() => setLoans(loans.filter((_, k) => k !== i))}>
                Remove loan {"ABC"[i]}
              </button>
            )}
          </div>
        </fieldset>
        ))}
      </div>
      <div className="row">
        {loans.length < 3 && (
          <button type="button" onClick={() => setLoans([...loans, noLoan])}>
            Add a loan
          </button>
        )}
        <button className="main" disabled={busy || reading}>
          Use these loans
        </button>
      </div>
    </form>
  );
}

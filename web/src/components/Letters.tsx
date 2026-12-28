import { useEffect, useState } from "react";
import type { Send } from "../App";
import { fetchLetter, type LetterDraft, type LetterItem, type View } from "../api";
import { CheckIcon, CopyIcon } from "./Icons";
import Midas from "./Midas";
import { capital, conditionText, ownName, rupees } from "../words";

type Props = { view: View; items: LetterItem[]; busy: boolean; send: Send; language: string; setLanguage: (code: string) => void };

export default function Letters({ view, items, busy, send, language, setLanguage }: Props) {
  const nextLoan = items.find((i) => i.next_topic !== null)?.loan ?? items[0]!.loan;
  const languages = view.letter_languages.length > 0 ? view.letter_languages : [{ code: "ta-IN", name: "Tamil" }];
  const [selectedLoan, setSelectedLoan] = useState(nextLoan);
  const [draft, setDraft] = useState<LetterDraft | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [wrote, setWrote] = useState(""); // the amount on the lender's paper
  const [result, setResult] = useState<"" | "met" | "refused">("");
  const [fee, setFee] = useState("");
  const [days, setDays] = useState("");
  const [value, setValue] = useState("");
  // What only the family knows. It goes into the letter here, in the browser, and nowhere else.
  const [blanks, setBlanks] = useState<Record<string, string>>({});
  const blank = (name: string) => (name === "Borrower name" ? name : `${selectedLoan} ${name}`);
  const fill = (text: string) => text.replace(/\[(Lender name|Loan number|Borrower name)\]/g, (gap, name: string) => blanks[blank(name)]?.trim() || gap);

  // Follow the next lender waiting for written confirmation as each one is confirmed.
  useEffect(() => {
    const active = items.find((i) => i.next_topic !== null)?.loan;
    if (active) setSelectedLoan(active);
    else if (!items.some((i) => i.loan === selectedLoan)) setSelectedLoan(items[0]!.loan);
  }, [items, view.step]);

  useEffect(() => {
    if (!languages.some((lang) => lang.code === language)) {
      setLanguage(languages[0]!.code);
    }
  }, [view.letter_languages, language]);

  const current = items.find((i) => i.loan === selectedLoan) ?? items[0]!;

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    setCopied(false);
    setWrote("");
    setResult("");
    setFee("");
    setDays("");
    setValue("");
    fetchLetter(view, current.loan, language)
      .then((d) => {
        if (alive) setDraft(d);
      })
      .catch((e: unknown) => {
        if (alive) {
          setDraft(null);
          setError(e instanceof Error ? e.message : "Could not load that letter.");
        }
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [view.id, view.step, current.loan, language]);

  const old = draft?.loan !== current.loan; // the last lender's letter stays on screen until the new one arrives

  const whole = (d: LetterDraft) => fill(d.translated ? `${d.translated}\n\n${d.english}` : d.english);

  async function copyLetter() {
    if (!draft) return;
    const text = whole(draft);
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Copy failed. Select the text and copy it manually.");
    }
  }

  return (
    <section className="letters" aria-labelledby="letters-title">
      <h2 id="letters-title">Get it in writing</h2>
      <Midas mood="explain">These are for you to send. I send nothing.</Midas>
      <div className="fields blanks">
        {[["Borrower name", "Your name"], ["Lender name", "This lender's name"], ["Loan number", "Loan number"]].map(([name, label]) => (
          <label key={name}>
            {label}
            <input maxLength={60} autoComplete="off" value={blanks[blank(name!)] ?? ""} onChange={(e) => setBlanks({ ...blanks, [blank(name!)]: e.target.value })} />
          </label>
        ))}
      </div>
      <p className="small">These three go into the letter on this page only. Midas never receives them and forgets them when you close the page.</p>
      <div className="letter-bar">
        <div className="row" role="group" aria-label="Letters">
          {items.map((item) => (
            <button
              key={`${item.kind}-${item.loan}`}
              type="button"
              aria-pressed={item.loan === current.loan}
              className="icon-btn"
              onClick={() => setSelectedLoan(item.loan)}
            >
              {item.confirmed && <CheckIcon />}
              <span>{capital(view.loans[item.loan]!.name)} lender{item.kind === "more_time" && " (more time)"}</span>
            </button>
          ))}
        </div>
        <label className="letter-lang">
          Letter language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            {languages.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.name} {ownName(lang)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <h3>
        {current.title}
        {current.confirmed && <span className="tag good">You marked this confirmed</span>}
      </h3>
      {view.conditions.filter((c) => c.loan === current.loan).map((c) => (
        <p className="alert" key={c.topic}>
          This lender said: {conditionText(c.text)}. Its reply must settle that too.
        </p>
      ))}
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {loading && !draft && (
        <p className="small" role="status">
          Drafting letter
        </p>
      )}
      {draft && (
        <>
          <p className="small">
            {draft.english_only
              ? "A draft for you to send. English draft only. Check before sending."
              : draft.language === "ta-IN"
                ? "A draft for you to send. Check before sending."
                : "A draft for you to send. Machine translated. Check before sending."}
          </p>
          <div className="letter-grid">
            {draft.translated && (
              <div className="letter-sheet">
                <h4>{draft.language_name}</h4>
                <pre className="letter-body" lang={draft.lang}>
                  {fill(draft.translated)}
                </pre>
              </div>
            )}
            <div className="letter-sheet">
              <h4>English</h4>
              <pre className="letter-body" lang="en">
                {fill(draft.english)}
              </pre>
            </div>
          </div>
          <div className="row">
            <button type="button" className="icon-btn" disabled={old} onClick={copyLetter}>
              {copied ? <CheckIcon /> : <CopyIcon />}
              <span>{copied ? "Copied" : "Copy letter"}</span>
            </button>
            {"share" in navigator && (
              <button type="button" disabled={old} onClick={() => void navigator.share({ text: whole(draft) }).catch(() => {})}>
                Share
              </button>
            )}
            <button type="button" disabled={old} onClick={() => print()}>
              Print
            </button>
            {current.next_topic && !current.asks_amount && !current.condition_required && current.fields.length === 0 && (
              <button
                type="button"
                className="main"
                disabled={busy || old}
                onClick={() => void send("/written", { loan: current.loan, what: current.next_topic })}
              >
                Mark as confirmed in writing
              </button>
            )}
          </div>
          {current.kind === "more_time" && <form className="wrote" onSubmit={(e) => {
            e.preventDefault();
            void send("/written", { loan: current.loan, what: "more time", days: Number(days) });
          }}>
            <label>
              New deadline in working days from today, if the lender agrees
              <input type="number" required min={view.loans[current.loan]!.deadline + 1} max={365} value={days} onChange={(e) => setDays(e.target.value)} />
            </label>
            <button className="main" disabled={busy || old}>Update deadline</button>
          </form>}
          {current.next_topic && (current.asks_amount || current.condition_required || current.fields.length > 0) && (
            <form
              className="wrote"
              onSubmit={(e) => {
                e.preventDefault();
                void send("/written", { loan: current.loan, what: current.next_topic,
                  amount: wrote ? Number(wrote) : undefined, condition_result: result || undefined,
                  fee: fee ? Number(fee) : undefined, days: days ? Number(days) : undefined, value: value ? Number(value) : undefined });
              }}
            >
              {current.asks_amount && <label>
                {current.next_topic === "payoff quote" ? "Amount to close the loan, as the lender wrote it, ₹" : "Amount due, as the lender wrote it, ₹"}
                <input type="number" inputMode="numeric" min={1} max={10_000_000} step={1} required value={wrote} onChange={(e) => setWrote(e.target.value)} />
              </label>}
              {current.condition_required && <label>
                What does the lender's written reply say about the condition?
                <select required value={result} onChange={(e) => setResult(e.target.value as typeof result)}>
                  <option value="">Choose the written outcome</option>
                  <option value="met">Condition met</option>
                  <option value="refused">Refused or condition not met</option>
                </select>
              </label>}
              {current.fields.includes("fee") && <label>
                Different fee on the paper, ₹ (optional)
                <input type="number" min={0} max={10000000} value={fee} onChange={(e) => setFee(e.target.value)} />
              </label>}
              {current.fields.includes("days") && <label>
                Different working days on the paper (optional)
                <input type="number" min={0} max={365} value={days} onChange={(e) => setDays(e.target.value)} />
              </label>}
              {current.fields.includes("value") && <label>
                Different jewel value on the paper, ₹ (optional)
                <input type="number" min={1} max={10000000} value={value} onChange={(e) => setValue(e.target.value)} />
              </label>}
              <button className="main" disabled={busy || old}>
                Mark as confirmed in writing
              </button>
              {current.quoted !== null && (
                <p className="alert" role="alert">
                  {current.next_topic === "payoff quote"
                    ? `${rupees(current.quoted)} is below what you owe or far above it, so the plan has not used it. Check the paper, or change what you owe in My loans.`
                    : `The lender wrote ${rupees(current.quoted)}, but this plan counts on ${rupees(view.plan.pay[current.loan] ?? 0)}. Change what you owe or the lender's limit in My loans, and Midas will redo the plan.`}
                </p>
              )}
            </form>
          )}
        </>
      )}
    </section>
  );
}

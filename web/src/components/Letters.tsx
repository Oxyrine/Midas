import { Fragment, useEffect, useState } from "react";
import type { Send } from "../App";
import { fetchLetter, type LetterDraft, type LetterItem, type Paper, type View } from "../api";
import { CheckIcon, CopyIcon } from "./Icons";
import Condition from "./Condition";
import Midas from "./Midas";
import { capital, conditionText, isOpen, jewelName, ownName, rupees } from "../words";

/** What a paper can say in numbers, as the label of its box. */
const WRITTEN: Record<string, string> = {
  payoff: "Amount to close the loan, ₹",
  due: "Amount due, ₹",
  release_fee: "Fee to free the jewel, ₹",
  join_fee: "Fee to combine the loans, ₹",
  release_days: "Working days until it returns the jewel",
  intake_days: "Working days to test the jewel",
  deadline: "Working days you now have to pay",
  value: "What it says the jewel is worth, ₹",
};

type Props = { view: View; items: LetterItem[]; busy: boolean; send: Send; language: string; setLanguage: (code: string) => void };

export default function Letters({ view, items, busy, send, language: usual, setLanguage: setUsual }: Props) {
  const turn = items.find((i) => i.next_topic !== null); // whose paper Midas is waiting for
  const nextLoan = turn?.loan ?? items[0]!.loan;
  const [selectedLoan, setSelectedLoan] = useState(nextLoan);
  const current = items.find((i) => i.loan === selectedLoan) ?? items[0]!;
  const languages = view.letter_languages.length > 0 ? view.letter_languages : [{ code: "ta-IN", name: "Tamil" }];
  // Each of the visitor's lenders gets its letter in what it speaks, until they pick another. English is on every letter anyway.
  const [picked, setPicked] = useState<Record<string, string>>({});
  const ready = (code: string) => languages.some((l) => l.code === code);
  const theirs = [picked[current.loan], view.loans[current.loan]!.ask_in, view.language].find((code) => code !== undefined && ready(code));
  const language = view.own ? theirs ?? languages[0]!.code : usual;
  const setLanguage = view.own ? (code: string) => setPicked({ ...picked, [current.loan]: code }) : setUsual;
  const [draft, setDraft] = useState<LetterDraft | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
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
    if (!ready(language)) {
      setLanguage(languages[0]!.code);
    }
  }, [view.letter_languages, language]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    setCopied(false);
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
      {view.conditions.filter((c) => c.loan === current.loan && isOpen(c)).map((c) => (
        <Condition key={c.topic} view={view} of={c} />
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
          </div>
          {current.asks && !old && (
            <Confirm
              key={`${view.step}-${current.loan}`}
              asks={current.asks}
              busy={busy}
              problem={current.quoted === null ? "" : unused(current.quoted, current.asks, view.plan.pay[current.loan] ?? 0)}
              send={(paper) => void send("/written", { loan: current.loan, what: current.next_topic, ...paper })}
            />
          )}
          {!current.asks && !current.confirmed && turn && !old && (
            <p>Midas settles one letter at a time. Next is the {view.loans[turn.loan]!.name} lender's.</p>
          )}
        </>
      )}
    </section>
  );
}

/** Why the plan has not used an amount the lender wrote. */
function unused(wrote: number, asks: Paper, plan: number) {
  switch (asks.numbers.find((n) => n.field === "amount")?.topic) {
    case "payoff":
      return `${rupees(wrote)} is below what you owe or far above it, so the plan has not used it. Check the paper, or change what you owe in My loans.`;
    case "due":
      return `The lender wrote ${rupees(wrote)}, but this plan counts on ${rupees(plan)}. Change what you owe or the lender's limit in My loans, and Midas will redo the plan.`;
    default:
      return `A fee of ${rupees(wrote)} is more than this could save, so the plan has not used it. Check the paper. If it is right, press “They said no”.`;
  }
}

/** The lender's answer on paper. The server refuses it until everything it must settle is here. */
function Confirm({ asks, busy, problem, send }: { asks: Paper; busy: boolean; problem: string; send: (paper: object) => void }) {
  const [wrote, setWrote] = useState<Record<string, string>>({});
  const [named, setNamed] = useState(false);
  const [met, setMet] = useState(false);
  const [missing, setMissing] = useState<Record<string, string>>({});
  /** What ties a box to the line under it that says why the form was held back. */
  const tied = (name: string) => ({ name, "aria-invalid": name in missing, "aria-describedby": name in missing ? `missing-${name}` : undefined });
  const why = (name: string) => missing[name] && <p className="missing" id={`missing-${name}`}>{missing[name]}</p>;
  const plain = !asks.numbers.length && !asks.jewel && !asks.condition;
  return (
    <form
      className="wrote"
      noValidate // the browser's own bubble is easy to miss, so the page says it
      onChange={(e) => {
        const { name } = e.target as unknown as HTMLInputElement;
        setMissing(({ [name]: _, ...rest }) => rest);
      }}
      onSubmit={(e) => {
        e.preventDefault();
        const bad = [...e.currentTarget.querySelectorAll<HTMLInputElement>("input:invalid")];
        setMissing(Object.fromEntries(bad.map((box) => [box.name, box.type === "checkbox"
          ? "Not confirmed yet. Tick this if the lender's reply says so. If it doesn't, ask the lender to add it."
          : box.validity.valueMissing ? "Enter the number from the lender's reply." : box.validationMessage])));
        if (bad[0]) return bad[0].focus();
        const numbers = Object.fromEntries(Object.entries(wrote).filter(([, n]) => n !== "").map(([field, n]) => [field, Number(n)]));
        send({ ...numbers, names_jewel: named, condition_met: met });
      }}
    >
      {!plain && <h4>What does the lender's written reply say?</h4>}
      {asks.jewel && (
        <>
          <label className="check">
            <input type="checkbox" required {...tied("jewel")} checked={named} onChange={(e) => setNamed(e.target.checked)} />
            It names {jewelName(asks.jewel)} and agrees to take it
          </label>
          {why("jewel")}
        </>
      )}
      {asks.condition && (
        <>
          <label className="check">
            <input type="checkbox" required {...tied("condition")} checked={met} onChange={(e) => setMet(e.target.checked)} />
            <span>It says this condition is met: {asks.condition.text ? conditionText(asks.condition.text) : "the one it spoke of"}</span>
          </label>
          {why("condition")}
        </>
      )}
      {asks.numbers.map(({ field, topic, needed }) => (
        <Fragment key={field}>
          <label>
            {WRITTEN[topic]}
            {!needed && " (if it says)"}
            <input
              type="number"
              {...tied(field)}
              inputMode="numeric"
              min={field === "value" || topic === "deadline" ? 1 : 0}
              max={field === "days" ? 365 : 10_000_000}
              step={1}
              required={needed}
              value={wrote[field] ?? ""}
              onChange={(e) => setWrote({ ...wrote, [field]: e.target.value })}
            />
          </label>
          {why(field)}
        </Fragment>
      ))}
      <div className="row">
        <button className="main" disabled={busy}>
          Mark as confirmed in writing
        </button>
        {asks.refusable && (
          <button type="button" disabled={busy} onClick={() => send({ refused: true })}>
            They said no
          </button>
        )}
      </div>
      {problem && (
        <p className="alert" role="alert">
          {problem}
        </p>
      )}
    </form>
  );
}

import { useEffect, useState } from "react";
import type { Send } from "../App";
import { fetchLetter, type LetterDraft, type LetterItem, type View } from "../api";
import { isRupees, jewelName, loansText, NUMBER, rupees, STATUS } from "../words";
import { CheckIcon, CopyIcon, DocumentIcon } from "./Icons";

export default function PlanPane({ view, busy, send }: { view: View; busy: boolean; send: Send }) {
  const { plan, plus, loans } = view;
  const fees = plus.filter((p) => p.topic.endsWith("_fee"));
  const closing = plus.filter((p) => p.topic === "payoff").map((p) => p.loan);
  const days = plus.filter((p) => !isRupees(p.topic));
  return (
    <section className="plan" aria-labelledby="plan-title">
      <div className="plan-hero">
        <div className="plan-hero-top">
          <h2 id="plan-title">Cash needed now</h2>
          <p className={`status ${view.status}`}>{STATUS[view.status]}</p>
        </div>
        <p className="cash-now" aria-live="polite">
          <b key={plan.cash_now}>{rupees(plan.cash_now)}</b>
          {fees.map((p) => (
            <span key={p.loan + p.topic}>
              plus lender {p.loan}'s {NUMBER[p.topic]}
            </span>
          ))}
          {closing.length > 0 && (
            <span>
              if {loansText(closing, "lender")} {closing.length === 1 ? "closes" : "close"} for what is owed
            </span>
          )}
        </p>
        <p className="plan-cash-meta">The family has {rupees(view.cash)}.</p>
        {plan.unfixed.length > 0 && (
          <p className="plan-short-note">
            {loansText(plan.unfixed)} {plan.unfixed.length === 1 ? "stays" : "stay"} short.
            {plan.cash_to_fix_all > plan.cash_now && ` Fixing every loan takes ${rupees(plan.cash_to_fix_all)}.`}
          </p>
        )}
      </div>

      <h3>The plan</h3>
      <ul className="steps">
        {plan.join && (
          <li>
            Combine {loansText(plan.join.takes, "loan")} into loan {plan.join.to}
          </li>
        )}
        {plan.close.map((id) => (
          <li key={id}>
            Close loan {id} for {rupees(loans[id]!.payoff)}
          </li>
        ))}
        {plan.moves
          .filter(([, from]) => !plan.join?.takes.includes(from))
          .map(([name, from, to]) => (
            <li key={name}>
              Move {jewelName(name)} from loan {from} to loan {to}
            </li>
          ))}
        {Object.entries(plan.pay).map(([id, n]) => (
          <li key={id}>
            Pay {rupees(n)} to lender {id}
          </li>
        ))}
        {!plan.join && !plan.close.length && !plan.moves.length && !Object.keys(plan.pay).length && <li>Nothing to pay or move</li>}
      </ul>
      {view.watch && <p className="watch">{view.watch}.</p>}
      {days.length > 0 && <p>Still unknown: {days.map((p) => `lender ${p.loan}'s ${NUMBER[p.topic]}`).join(", ")}.</p>}

      <h3>Why this step</h3>
      <p className="why">{view.why}</p>

      {view.phase === "done" && view.letters.length > 0 && <Letters view={view} items={view.letters} busy={busy} send={send} />}
    </section>
  );
}

function Letters({ view, items, busy, send }: { view: View; items: LetterItem[]; busy: boolean; send: Send }) {
  const nextLoan = items.find((i) => i.next_topic !== null)?.loan ?? items[0]!.loan;
  const languages = view.letter_languages.length > 0 ? view.letter_languages : [{ code: "ta-IN", name: "Tamil" }];
  const [selectedLoan, setSelectedLoan] = useState(nextLoan);
  const [language, setLanguage] = useState(languages[0]!.code);
  const [draft, setDraft] = useState<LetterDraft | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);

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

  async function copyLetter() {
    if (!draft) return;
    const text = draft.translated ? `${draft.translated}\n\n${draft.english}` : draft.english;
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
      <h3 id="letters-title" className="letters-heading">
        <DocumentIcon />
        <span>Get it in writing</span>
      </h3>
      <div className="letter-tabs" role="tablist" aria-label="Letters">
        {items.map((item) => (
          <button
            key={`${item.kind}-${item.loan}`}
            type="button"
            role="tab"
            aria-selected={item.loan === current.loan}
            className={item.confirmed ? "letter-tab confirmed" : "letter-tab"}
            onClick={() => setSelectedLoan(item.loan)}
          >
            {item.kind === "more_time" ? `Lender ${item.loan} (more time)` : `Lender ${item.loan}`}
            {item.confirmed ? " ✓" : ""}
          </button>
        ))}
      </div>
      <p className="letter-title">
        <strong>{current.title}</strong>
        {current.confirmed ? " — Confirmed in writing" : ""}
      </p>
      <label className="letter-lang">
        Letter language
        <select value={language} onChange={(e) => setLanguage(e.target.value)}>
          {languages.map((lang) => (
            <option key={lang.code} value={lang.code}>
              {lang.name}
            </option>
          ))}
        </select>
      </label>
      {error && (
        <p className="doubt" role="alert">
          {error}
        </p>
      )}
      {loading && !draft && (
        <p className="letter-note" role="status">
          Drafting letter
        </p>
      )}
      {draft && (
        <>
          <p className="letter-note">
            {draft.english_only
              ? "Draft for the family to send. English draft only. Check before sending."
              : draft.language === "ta-IN"
                ? "Draft for the family to send. Check before sending."
                : "Draft for the family to send. Machine translated. Check before sending."}
          </p>
          <div className="letter-grid">
            {draft.translated && (
              <div className="letter-sheet">
                <div className="letter-sheet-head">{draft.language_name}</div>
                <pre className="letter-body" lang={draft.lang}>
                  {draft.translated}
                </pre>
              </div>
            )}
            <div className="letter-sheet is-english">
              <div className="letter-sheet-head">English</div>
              <pre className="letter-body" lang="en">
                {draft.english}
              </pre>
            </div>
          </div>
          <div className="row">
            <button type="button" className="icon-btn" onClick={copyLetter}>
              {copied ? <CheckIcon /> : <CopyIcon />}
              <span>{copied ? "Copied" : "Copy letter"}</span>
            </button>
            {current.next_topic && (
              <button
                type="button"
                className="main"
                disabled={busy}
                onClick={() => void send("/written", { loan: current.loan, what: current.next_topic })}
              >
                Confirmed in writing (simulated)
              </button>
            )}
          </div>
        </>
      )}
    </section>
  );
}

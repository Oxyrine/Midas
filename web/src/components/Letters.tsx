import { useEffect, useState } from "react";
import type { Send } from "../App";
import { fetchLetter, type LetterDraft, type LetterItem, type View } from "../api";
import { CheckIcon, CopyIcon } from "./Icons";
import Midas from "./Midas";
import { ownName } from "../words";

type Props = { view: View; items: LetterItem[]; busy: boolean; send: Send; language: string; setLanguage: (code: string) => void };

export default function Letters({ view, items, busy, send, language, setLanguage }: Props) {
  const nextLoan = items.find((i) => i.next_topic !== null)?.loan ?? items[0]!.loan;
  const languages = view.letter_languages.length > 0 ? view.letter_languages : [{ code: "ta-IN", name: "Tamil" }];
  const [selectedLoan, setSelectedLoan] = useState(nextLoan);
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

  const old = draft?.loan !== current.loan; // the last lender's letter stays on screen until the new one arrives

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
      <h2 id="letters-title">Get it in writing</h2>
      <Midas mood="explain">These are for you to send. I send nothing.</Midas>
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
              <span>{item.kind === "more_time" ? `Lender ${item.loan} (more time)` : `Lender ${item.loan}`}</span>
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
        {current.confirmed && <span className="tag good">Confirmed in writing</span>}
      </h3>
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
              ? "Draft for the family to send. English draft only. Check before sending."
              : draft.language === "ta-IN"
                ? "Draft for the family to send. Check before sending."
                : "Draft for the family to send. Machine translated. Check before sending."}
          </p>
          <div className="letter-grid">
            {draft.translated && (
              <div className="letter-sheet">
                <h4>{draft.language_name}</h4>
                <pre className="letter-body" lang={draft.lang}>
                  {draft.translated}
                </pre>
              </div>
            )}
            <div className="letter-sheet">
              <h4>English</h4>
              <pre className="letter-body" lang="en">
                {draft.english}
              </pre>
            </div>
          </div>
          <div className="row">
            <button type="button" className="icon-btn" disabled={old} onClick={copyLetter}>
              {copied ? <CheckIcon /> : <CopyIcon />}
              <span>{copied ? "Copied" : "Copy letter"}</span>
            </button>
            <button type="button" disabled={old} onClick={() => print()}>
              Print
            </button>
            {current.next_topic && (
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
        </>
      )}
    </section>
  );
}

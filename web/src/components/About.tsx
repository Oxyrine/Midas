import { useEffect, useState } from "react";
import { fetchSampleLetter, type LetterDraft, type LetterLanguage } from "../api";
import { Bust } from "./King";
import ask from "../ask.webp"; // a new picture gets a new name, so nobody sees an old copy
import Languages from "./Languages";

const REPO = "https://github.com/Oxyrine/Midas";

const QUESTIONS = [
  ["Does Midas call my own lender?", "No. It tells you what to ask, in your lender's language, and can read the question aloud. You tell it what the lender said. In the sample family, you play the lenders."],
  ["Is my plan saved?", "Yes, in your own browser, because lenders can take days to answer. You can delete it at any time. Letters are filled in on your device."],
  ["What if a lender says no?", "Midas drops that option and works out the next cheapest plan. If the cash can't cover every loan, it drafts a letter asking for more time."],
  ["Does AI do the sums?", "No, ordinary code does every sum. AI turns what a lender says into facts, and Midas reads each amount back before using it."],
  ["Which languages does it speak?", "Tamil, Hindi, Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia and English. Pick one for yourself and one for each lender. The loan form and the reasons for a plan are in English."],
  ["What does it cost?", "Nothing. Midas is free to use and never takes a payment."],
  ["Is this financial advice?", "No. It is a sum based on what the lenders said. Only a lender's written reply settles it."],
] as const;

/** Under the opening screen: how a rescue goes, what the family is left with, and where Midas stops. */
export default function About({ languages, ...choice }: { languages: LetterLanguage[]; language: string; setLanguage: (code: string) => void }) {
  return (
    <div className="about white">
      <section className="how" id="how" aria-labelledby="how-title">
        <h2 id="how-title">How it works</h2>
        <ol>
          <li>
            <h3>Enter your loans</h3>
            <p>What you pledged, what you owe and the cash you have. Type it or say it.</p>
          </li>
          <li>
            <h3>Ask each lender</h3>
            <p>Midas gives you one question at a time, in that lender's language, to read out or play.</p>
          </li>
          <li>
            <h3>Tell Midas the answer</h3>
            <p>It redoes the sums each time. “I must ask my manager” never counts as a yes.</p>
          </li>
          <li>
            <h3>Get it in writing</h3>
            <p>Midas writes a letter to each lender in the plan, for you to check and send.</p>
          </li>
        </ol>
        <img src={ask} width="1440" height="820" loading="lazy" alt="A plan in Midas. On the left is the next question to ask, whether the bangle lender will release one bangle, with four answers to choose from. On the right are the cash needed now, what to do with it and the gold on each loan." />
      </section>

      <SampleLetter languages={languages} {...choice} />

      <section className="never green" aria-labelledby="never-title">
        <h2 id="never-title">What Midas never does</h2>
        <ul>
          <li>Asks for an OTP, PIN, card or payment</li>
          <li>Sends a letter or moves any gold for you</li>
          <li>Counts “maybe” as a yes</li>
          <li>Uses an amount you haven't accepted</li>
        </ul>
      </section>

      <section className="questions" id="questions" aria-labelledby="questions-title">
        <h2 id="questions-title">Questions</h2>
        <Bust mood="listen" />
        <div>
          {QUESTIONS.map(([question, answer]) => (
            <details key={question}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}

/** The demo family's letter, in whichever language the visitor picks. */
function SampleLetter({ languages, language, setLanguage }: { languages: LetterLanguage[]; language: string; setLanguage: (code: string) => void }) {
  const [letter, setLetter] = useState<LetterDraft | null>(null);
  const [error, setError] = useState("");
  const [tries, setTries] = useState(0);
  useEffect(() => {
    let alive = true;
    setError("");
    fetchSampleLetter(language).then(
      (l) => alive && setLetter(l),
      (e: Error) => alive && setError(e.message),
    );
    return () => {
      alive = false;
    };
  }, [language, tries]);
  return (
    <section className="by-post" id="letters" aria-labelledby="by-post-title">
      <div>
        <h2 id="by-post-title">Letters in ten languages</h2>
        <p>A spoken yes is easy to forget. When your lenders have answered, Midas drafts a letter to each lender in the plan. You check it, print it and send it.</p>
        <p id="pick-language">Pick a language to read a sample.</p>
        <Languages
          all={languages}
          chosen={language}
          labelledBy="pick-language"
          pick={(code) => {
            setLanguage(code);
            setTries((n) => n + 1); // the same language again tries a failed letter again
          }}
        />
      </div>
      <div className="sample-letter" aria-live="polite">
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        {letter && !error && (
          <div className="letter-grid">
            {letter.translated && (
              <div className="letter-sheet">
                <h3>{letter.language_name}</h3>
                <pre className="letter-body" lang={letter.lang}>
                  {letter.translated}
                </pre>
              </div>
            )}
            <div className="letter-sheet">
              <h3>English</h3>
              <pre className="letter-body" lang="en">
                {letter.english}
              </pre>
            </div>
          </div>
        )}
        {letter && !error && letter.translated && letter.language !== "ta-IN" && <p className="small">Machine translated, then corrected. Check it before sending.</p>}
      </div>
    </section>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-foot green">
      <p className="site-name">Midas</p>
      <nav aria-label="Footer">
        <a href="#how">How it works</a>
        <a href="#letters">Letters</a>
        <a href="#questions">Questions</a>
        <a href="/privacy/">Privacy and use</a>
        <a href={REPO}>Source code</a>
        <a href={`${REPO}/issues`}>Report a problem</a>
      </nav>
      <p className="small">Lenders are simulated in this version. Midas gives sums, not financial advice.</p>
    </footer>
  );
}

import { useEffect, useRef, useState } from "react";
import type { Send } from "../App";
import type { Saved, View } from "../api";
import { keptSummary } from "../plan";
import { openingLoad } from "../scale";
import { againText, capital, jewelName, rupees } from "../words";
import Languages from "./Languages";
import { Rupees } from "./Midas";
import Stage from "./Stage";
import Story, { storyOf } from "./Story";

type Props = {
  view: View;
  busy: boolean;
  send: Send;
  /** Opens the form for the visitor's own loans. */
  edit: () => void;
  /** A plan of theirs that this browser still has. */
  kept: Saved | null;
  open: (plan: Saved) => void;
  forget: () => void;
  playLender: () => void;
  setLanguage: (code: string) => void;
};

/** The first screen, about a sample family, and the same scale once the visitor's own loans are on it. */
export default function Opening({ view, busy, send, edit, kept, open, forget, playLender, setLanguage }: Props) {
  const { own } = view;
  const [story, setStory] = useState<"new" | "open" | "told">("new");
  // The scale opens with every loan on its own. Then the spare gold lands, unless the visitor got there first.
  const [off, setOff] = useState(true);
  const lands = useRef(0);
  useEffect(() => {
    lands.current = setTimeout(() => setOff(false), 1100);
    return () => clearTimeout(lands.current);
  }, []);
  const weigh = (alone: boolean) => {
    clearTimeout(lands.current);
    setOff(alone);
  };
  const steps = storyOf(view);
  if (story === "open" && steps.length)
    return (
      <main id="main" className="opening">
        <Story steps={steps} busy={busy} start={edit} sample={() => send("/go")} close={() => setStory("told")} />
      </main>
    );

  const load = openingLoad(view);
  const { one_by_one, together } = view.opening;
  const about = kept && keptSummary();
  const several = Object.keys(view.loans).length > 1;
  const swings = several && one_by_one > 0;
  return (
    <main id="main" className="opening">
      <Stage
        load={load}
        off={off && swings}
        className={own || about ? "" : "new"}
        title={own ? ["What your loans", "need now"] : ["Keep the family gold", "for less cash"]}
        left={<Pan view={view} of={load.weights} says="Short by" />}
        right={<Pan view={view} of={load.room} says="To spare" />}
        foot={own ? (
          <div className="speaks white">
            <p>Your plan is kept in this browser until you delete it.</p>
          </div>
        ) : (
          <div className="speaks white">
            <p id="speaks">Letters in ten languages</p>
            <Languages
              all={view.letter_languages}
              labelledBy="speaks"
              pick={(code) => {
                setLanguage(code);
                document.getElementById("letters")?.scrollIntoView();
              }}
            />
          </div>
        )}
      >
        {about ? (
          <div className="kept">
            <h2>Your plan</h2>
            <p className="sum">
              <Rupees n={about.cash_now} /> needed now
            </p>
            <ul>
              <li>You have {rupees(about.cash)}.</li>
              {about.lenders > 0 && <li>{about.lenders === 1 ? "1 lender has" : `${about.lenders} lenders have`} still to answer.</li>}
              {about.letters > 0 && <li>{about.letters === 1 ? "1 letter is" : `${about.letters} letters are`} not confirmed yet.</li>}
              {about.conditions > 0 && <li>{about.conditions === 1 ? "1 condition is" : `${about.conditions} conditions are`} still open.</li>}
              <li>
                <b>Next:</b> {about.next}.
              </li>
            </ul>
            <p className="small">Last changed {new Date(about.changed).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "numeric", minute: "2-digit" })}</p>
          </div>
        ) : swings ? (
          <div className="choice" role="group" aria-label="What it takes to keep the gold">
            <button type="button" aria-pressed={off} onClick={() => weigh(true)}>
              One by one <Rupees n={one_by_one} />
            </button>
            <button type="button" aria-pressed={!off} onClick={() => weigh(false)}>
              Together <Rupees n={Math.max(0, -together)} />
            </button>
          </div>
        ) : (
          <p className="sum">{one_by_one > 0 ? <>Your gold loan is <Rupees n={one_by_one} /> over its limit</> : several ? "Every gold loan is within its limit" : "Your gold loan is within its limit"}</p>
        )}
        {!own && !about && swings && <p className="small sample-note">What it would take a sample family with {Object.keys(view.loans).length} loans</p>}
        {own && view.again.length > 0 && (
          <div className="kept">
            <p>You changed your loans, so ask again:</p>
            <ul>
              {againText(view).map((line) => (
                <li key={line}>{line}.</li>
              ))}
            </ul>
          </div>
        )}
        {!about && <p className="lead">
          {!own
            ? "Enter your gold loans. Midas works out what to pay if your lenders agree, tells you what to ask, and writes the letters."
            : one_by_one === 0
              ? "There is enough gold behind what you owe, so you don't need to pay anything extra now."
              : several
                ? "Paying together works only if your lenders agree. Midas tells you what to ask each one, and redoes the sums after every answer."
                : "Midas checks what your cash can cover and writes the letter to your lender."}
        </p>}
        {own ? (
          one_by_one > 0 && (
            <button type="button" className="main big" disabled={busy} onClick={() => send("/go")}>
              {view.next.action === "ask" ? "See what to ask first" : "See my plan"}
            </button>
          )
        ) : (
          <button type="button" className="main big" disabled={busy} onClick={kept ? () => open(kept) : edit}>
            {kept ? "Continue my plan" : "Enter my loans"}
          </button>
        )}
        <div className="row">
          {(own || kept) && (
            <button type="button" className="plain" disabled={busy} onClick={edit}>
              {own ? "Change my loans" : "Enter new loans"}
            </button>
          )}
          {(own || kept) && (
            <button type="button" className="plain" disabled={busy} onClick={forget}>
              Delete my plan
            </button>
          )}
          {!own && (
            <button type="button" className="plain" disabled={busy} onClick={() => send("/go")}>
              Try a sample family
            </button>
          )}
          {!own && !kept && steps.length > 0 && (
            <button type="button" className="plain" autoFocus={story === "told"} onClick={() => setStory("open")}>
              New here? Let me explain
            </button>
          )}
        </div>
        <p className="small">Midas needs amounts only. Leave out names, phone numbers and loan numbers. It never asks for an OTP or a payment.</p>
      </Stage>
      <section className="pledges white" aria-labelledby="pledges-title">
        <header>
          <h2 id="pledges-title">{own ? "Your loans" : "The sample family"}</h2>
          <p>
            {own ? "You have" : "They have"} {rupees(view.cash)} in cash.
          </p>
          {!own && (
            <button type="button" disabled={busy} onClick={playLender}>
              Play their lender yourself
            </button>
          )}
        </header>
        <table>
          <thead>
            <tr>
              <th scope="col">Loan</th>
              <th scope="col">Gold pledged</th>
              <th scope="col">Owed</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(view.loans).map(([id, loan]) => (
              <tr key={id}>
                <th scope="row">{capital(loan.name)} loan</th>
                <td>
                  <ul>
                    {loan.items.map((j) => (
                      <li key={j.name}>
                        {jewelName(j.name)} <b>{rupees(j.value)}</b>
                        {j.must_keep && ", must keep"}
                      </li>
                    ))}
                  </ul>
                </td>
                <td>{rupees(loan.owed)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="small">
          {own
            ? "This is a sum, not an offer. The lenders still have to agree."
            : "This family is made up, and so are the amounts on the scale. Lenders are simulated in this version."}
        </p>
      </section>
    </main>
  );
}

/** What lies in a pan, in words. */
const Pan = ({ view, of, says }: { view: View; of: { loan: string; amount: number }[]; says: string }) =>
  of.length > 0 && (
    <>
      <p>{says}</p>
      <ul>
        {of.map(({ loan, amount }) => (
          <li key={loan}>
            {capital(view.loans[loan]!.name)} <b>{rupees(amount)}</b>
          </li>
        ))}
      </ul>
    </>
  );

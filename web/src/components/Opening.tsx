import { useEffect, useRef, useState } from "react";
import type { Send } from "../App";
import type { View } from "../api";
import { openingLoad } from "../scale";
import { jewelName, rupees } from "../words";
import HouseholdForm from "./HouseholdForm";
import Languages from "./Languages";
import { Rupees, Scale } from "./Midas";
import Story, { storyOf } from "./Story";

type Props = { view: View; busy: boolean; send: Send; turnOffMic: () => void; playLender: () => void; setLanguage: (code: string) => void };

export default function Opening({ view, busy, send, turnOffMic, playLender, setLanguage }: Props) {
  const [editing, setEditing] = useState(false);
  const [story, setStory] = useState<"new" | "open" | "told">("new");
  const change = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);
  // The form takes the place of this screen, so leaving it puts the visitor back on the button they pressed,
  // but shows the top, where the scale weighs the new loans.
  useEffect(() => {
    if (wasEditing.current && !editing) {
      change.current?.focus({ preventScroll: true });
      scrollTo(0, 0);
    }
    wasEditing.current = editing;
  }, [editing]);

  if (editing) return <HouseholdForm view={view} busy={busy} send={send} done={() => setEditing(false)} />;

  const steps = storyOf(view);
  if (story === "open" && steps.length)
    return (
      <main id="main" className="opening">
        <Story view={view} steps={steps} busy={busy} start={() => send("/go")} close={() => setStory("told")} />
      </main>
    );

  const several = Object.keys(view.loans).length > 1;
  const { one_by_one, together } = view.opening;
  return (
    <main id="main" className="opening">
      <section className="stage">
        <h1>Keep the family gold for less cash</h1>
        <div className="weighing">
          {steps.length > 0 && (
            <button type="button" className="bubble" autoFocus={story === "told"} onClick={() => setStory("open")}>
              New here? Tap me and I'll explain.
            </button>
          )}
          <Scale load={openingLoad(view)} />
          <Sum {...{ one_by_one, together, several }} />
        </div>
        <div className="pitch">
          <p className="lead">
            {one_by_one > 0
              ? "Midas calls each gold loan lender, asks what it will allow, and finds the least the family needs to pay."
              : "There is enough gold behind what is owed, so there is nothing to fix. Change the loans to try others."}
          </p>
          <div className="row">
            <button type="button" className="main big" disabled={busy} onClick={() => send("/go")}>
              Call the first lender
            </button>
            <button type="button" className="big" disabled={busy} onClick={playLender}>
              Play the lender yourself
            </button>
          </div>
          <p className="small">Lenders are simulated in this version. What you type or say is sent to Sarvam, so please don't enter anyone's real details.</p>
        </div>
        <div className="speaks">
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
      </section>
      <section className="pledges" aria-labelledby="pledges-title">
        <header>
          <h2 id="pledges-title">The loans</h2>
          <p>The family has {rupees(view.cash)} in cash.</p>
          <button
            type="button"
            ref={change}
            disabled={busy}
            onClick={() => {
              turnOffMic(); // the form has a microphone of its own
              setEditing(true);
            }}
          >
            Change the loans
          </button>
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
                <th scope="row">Loan {id}</th>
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
        <p className="small">This is a sum, not an offer. The lenders still have to agree.</p>
      </section>
    </main>
  );
}

/** What the scale is showing, in figures. */
function Sum({ one_by_one, together, several }: { one_by_one: number; together: number; several: boolean }) {
  if (one_by_one <= 0) return <p className="sum">{several ? "Every gold loan is within its limit" : "This gold loan is within its limit"}</p>;
  if (!several) return <p className="sum">This gold loan is <Rupees n={one_by_one} /> over its limit</p>;
  return (
    <p className="sum">
      <Rupees n={one_by_one} /> one by one, {together < 0 ? <Rupees n={-together} /> : "nothing"} together
    </p>
  );
}

import { useEffect, useRef, useState } from "react";
import type { Send } from "../App";
import type { View } from "../api";
import { openingLoad } from "../scale";
import { jewelName, rupees } from "../words";
import HouseholdForm from "./HouseholdForm";
import Languages from "./Languages";
import { Rupees } from "./Midas";
import Stage from "./Stage";
import Story, { storyOf } from "./Story";

type Props = { view: View; busy: boolean; send: Send; turnOffMic: () => void; playLender: () => void; setLanguage: (code: string) => void };

export default function Opening({ view, busy, send, turnOffMic, playLender, setLanguage }: Props) {
  const [editing, setEditing] = useState(false);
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
        <Story steps={steps} busy={busy} start={() => send("/go")} close={() => setStory("told")} />
      </main>
    );

  const load = openingLoad(view);
  const { one_by_one, together } = view.opening;
  const several = Object.keys(view.loans).length > 1;
  const swings = several && one_by_one > 0;
  return (
    <main id="main" className="opening">
      <Stage
        load={load}
        off={off && swings}
        title={["Keep the family gold", "for less cash"]}
        left={<Pan of={load.weights} says="Short by" />}
        right={<Pan of={load.room} says="To spare" />}
        foot={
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
        }
      >
        {swings ? (
          <div className="choice" role="group" aria-label="What it takes to keep the gold">
            <button type="button" aria-pressed={off} onClick={() => weigh(true)}>
              One by one <Rupees n={one_by_one} />
            </button>
            <button type="button" aria-pressed={!off} onClick={() => weigh(false)}>
              Together <Rupees n={Math.max(0, -together)} />
            </button>
          </div>
        ) : (
          <p className="sum">{one_by_one > 0 ? <>This gold loan is <Rupees n={one_by_one} /> over its limit</> : several ? "Every gold loan is within its limit" : "This gold loan is within its limit"}</p>
        )}
        <p className="lead">
          {one_by_one > 0
            ? "Midas calls each gold loan lender, asks what it will allow, and finds the least the family needs to pay."
            : "There is enough gold behind what is owed, so there is nothing to fix. Change the loans to try others."}
        </p>
        <button type="button" className="main big" disabled={busy} onClick={() => send("/go")}>
          Call the first lender
        </button>
        <div className="row">
          {steps.length > 0 && (
            <button type="button" className="plain" autoFocus={story === "told"} onClick={() => setStory("open")}>
              New here? Let me explain
            </button>
          )}
          <button type="button" className="plain" disabled={busy} onClick={playLender}>
            Play the lender yourself
          </button>
        </div>
        <p className="small">Lenders are simulated in this version. What you type or say is sent to Sarvam, so please don't enter anyone's real details.</p>
      </Stage>
      <section className="pledges white" aria-labelledby="pledges-title">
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

/** What lies in a pan, in words. */
const Pan = ({ of, says }: { of: { loan: string; amount: number }[]; says: string }) =>
  of.length > 0 && (
    <>
      <p>{says}</p>
      <ul>
        {of.map(({ loan, amount }) => (
          <li key={loan}>
            Loan {loan} <b>{rupees(amount)}</b>
          </li>
        ))}
      </ul>
    </>
  );

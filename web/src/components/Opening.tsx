import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { Send } from "../App";
import type { View } from "../api";
import { jewelName, rupees } from "../words";
import HouseholdForm from "./HouseholdForm";
import { JewelIcon } from "./Icons";
import Parrot from "./Parrot";

type Props = { view: View; busy: boolean; send: Send; turnOffMic: () => void; playLender: () => void };

export default function Opening({ view, busy, send, turnOffMic, playLender }: Props) {
  const [editing, setEditing] = useState(false);
  const change = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);
  // The form takes the place of this screen, so leaving it puts the visitor back on the button they pressed.
  useEffect(() => {
    if (wasEditing.current && !editing) change.current?.focus();
    wasEditing.current = editing;
  }, [editing]);

  if (editing) return <HouseholdForm view={view} busy={busy} send={send} done={() => setEditing(false)} />;

  const several = Object.keys(view.loans).length > 1;
  const { one_by_one, together } = view.opening;
  return (
    <main id="main" className="opening">
      <div className="opening-top">
        <Headline {...{ one_by_one, together, several }} />
        <Parrot pose="greet">I'm Midas. I'll ring each lender and find the least cash that keeps your gold.</Parrot>
      </div>
      {several && one_by_one > 0 && <Pool view={view} />}
      <div className="opening-more">
        <div className="pitch">
          <p className="lead">
            {one_by_one > 0 && several && "That is how far the family's gold loans are over their limits: first one loan at a time, then with all their gold counted together. "}
            {one_by_one > 0
              ? "This is a sum, not an offer. The lenders still have to agree, so Midas calls each one, asks what it will allow, and finds the cheapest way to keep the gold."
              : "There is enough gold behind what is owed, so there is nothing to fix. Change the loans to try another family."}
          </p>
          <div className="row">
            <button type="button" className="main big" disabled={busy} onClick={() => send("/go")}>
              Call the first lender
            </button>
            <button type="button" className="big" disabled={busy} onClick={playLender}>
              Play the lender yourself
            </button>
          </div>
          <p className="small">What you type or say is sent to Sarvam to be understood. Use made-up details only.</p>
        </div>
        <section className="pledges" aria-labelledby="pledges-title">
          <header>
            <h2 id="pledges-title">What is pledged</h2>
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
            <thead className="hidden">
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
                        <li className="gold" key={j.name}>
                          <JewelIcon name={j.name} />
                          <span>
                            {jewelName(j.name)} {rupees(j.value)}
                            {j.must_keep && ", must keep"}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </td>
                  <td>owes {rupees(loan.owed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </main>
  );
}

function Headline({ one_by_one, together, several }: { one_by_one: number; together: number; several: boolean }) {
  const sum = <b key={one_by_one}>{rupees(one_by_one)}</b>;
  if (one_by_one <= 0) return <h1>{several ? "Every gold loan is within its limit" : "This gold loan is within its limit"}</h1>;
  if (!several) return <h1>This gold loan is {sum} over its limit</h1>;
  return (
    <h1>
      <span>{sum} one by one, </span>
      <span>{together < 0 ? <b key={together}>{rupees(-together)}</b> : "nothing"} together</span>
    </h1>
  );
}

const grow = (n: number) => ({ flexGrow: n }) as CSSProperties;

/** The headline drawn to one rupee scale: what some loans lack, over the room the others have. */
function Pool({ view }: { view: View }) {
  const loans = Object.entries(view.loans);
  const { one_by_one, together } = view.opening;
  const short = loans.filter(([, l]) => l.short > 0);
  const roomy = loans.filter(([, l]) => l.room > 0);
  // With mixed limits the two rows would not share a scale, so the headline stands alone.
  const spare = roomy.reduce((n, [, l]) => n + l.room, 0);
  if (Math.abs(spare - one_by_one - together) > one_by_one / 200) return null;
  return (
    <div className="pool">
      <ul className="pool-row">
        {short.map(([id, l]) => (
          <li key={id} className="lacks" style={grow(l.short)}>
            <span>
              Loan {id} is short by <b>{rupees(l.short)}</b>
            </span>
          </li>
        ))}
        {together > 0 && <li aria-hidden="true" style={grow(together)} />}
      </ul>
      <ul className="pool-row">
        {roomy.map(([id, l]) => (
          <li key={id} className="has" style={grow(l.room)}>
            <span>
              Loan {id} has room for <b>{rupees(l.room)}</b>
            </span>
          </li>
        ))}
        {together < 0 && <li className="lacks" aria-hidden="true" style={grow(-together)} />}
      </ul>
      <p>{together < 0 ? `${rupees(-together)} still missing` : `${rupees(together)} to spare`}</p>
    </div>
  );
}

import { useState } from "react";
import type { Send } from "../App";
import type { View } from "../api";
import { jewelName, rupees } from "../words";
import HouseholdForm from "./HouseholdForm";

type Props = { view: View; busy: boolean; send: Send; playLender: () => void };

export default function Opening({ view, busy, send, playLender }: Props) {
  const [editing, setEditing] = useState(false);
  const { one_by_one, together } = view.opening;
  const count = Object.keys(view.loans).length;
  return (
    <main id="main" className="opening">
      <h1>
        <span className="sum">
          <span>Fixing the family's {count === 1 ? "gold loan" : "gold loans one by one"} takes</span>
          <b key={one_by_one}>{rupees(one_by_one)}</b>
        </span>
        <span className="sum">
          <span>{together < 0 ? "Taken together, they are over by only" : "Taken together, they have room for"}</span>
          <b key={together}>{rupees(Math.abs(together))}</b>
        </span>
      </h1>
      <p className="lead">
        This is a sum, not an offer. The lenders still have to agree. The family has {rupees(view.cash)}, so Midas calls each
        lender and asks what it will allow.
      </p>

      <table className="loans-table">
        <caption className="hidden">The family's gold loans</caption>
        <thead>
          <tr>
            <th scope="col">Loan</th>
            <th scope="col">Gold pledged</th>
            <th scope="col">Owed</th>
            <th scope="col">Against its limit</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(view.loans).map(([id, loan]) => (
            <tr key={id}>
              <th scope="row">{id}</th>
              <td>
                {loan.items.map((j) => (
                  <span className="pledged" key={j.name}>
                    {jewelName(j.name)} {rupees(j.value)}
                    {j.must_keep && ", must keep"}
                  </span>
                ))}
              </td>
              <td>{rupees(loan.owed)}</td>
              <td>{loan.short ? `Short by ${rupees(loan.short)}` : `Room for ${rupees(loan.room)}`}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="row">
        <button className="main" disabled={busy} onClick={() => send("/go")}>
          Call the first lender
        </button>
        <button disabled={busy} onClick={playLender}>
          Play the lender yourself
        </button>
        <button className="quiet" disabled={busy} aria-expanded={editing} onClick={() => setEditing(!editing)}>
          {editing ? "Close the form" : "Change the loans"}
        </button>
      </div>
      <p className="privacy">What you type or say is sent to Sarvam to be understood. Use made-up details only.</p>
      {editing && <HouseholdForm view={view} busy={busy} send={send} done={() => setEditing(false)} />}
    </main>
  );
}

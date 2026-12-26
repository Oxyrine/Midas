import { useState } from "react";
import type { Send } from "../App";
import type { View } from "../api";
import { jewelName, rupees } from "../words";
import HouseholdForm from "./HouseholdForm";
import { ArrowRightIcon, JewelIcon } from "./Icons";

type Props = { view: View; busy: boolean; send: Send; playLender: () => void };

export default function Opening({ view, busy, send, playLender }: Props) {
  const [editing, setEditing] = useState(false);
  const { one_by_one, together } = view.opening;
  const count = Object.keys(view.loans).length;
  return (
    <main id="main" className="opening">
      <div className="opening-stage">
        <div className="opening-pitch">
          <h1>
            <span className="sum sum-before">
              <span>Fixing the family's {count === 1 ? "gold loan" : "gold loans one by one"} takes</span>
              <b key={one_by_one}>{rupees(one_by_one)}</b>
            </span>
            <span className="sum-step" aria-hidden="true">
              <span className="sum-line" />
              <span className="sum-word">versus</span>
              <span className="sum-line" />
            </span>
            <span className="sum sum-after">
              <span>{together < 0 ? "Taken together, they are over by only" : "Taken together, they have room for"}</span>
              <b key={together}>{rupees(Math.abs(together))}</b>
            </span>
          </h1>
          <p className="lead">
            This is a sum, not an offer. The lenders still have to agree. The family has {rupees(view.cash)}, so Midas calls each
            lender and asks what it will allow.
          </p>
          <div className="row opening-actions">
            <button type="button" className="main icon-btn" disabled={busy} onClick={() => send("/go")}>
              <span>Call the first lender</span>
              <ArrowRightIcon />
            </button>
            <button type="button" disabled={busy} onClick={playLender}>
              Play the lender yourself
            </button>
            <button type="button" className="quiet" disabled={busy} aria-expanded={editing} onClick={() => setEditing(!editing)}>
              {editing ? "Close the form" : "Change the loans"}
            </button>
          </div>
          <p className="privacy">What you type or say is sent to Sarvam to be understood. Use made-up details only.</p>
        </div>

        <aside className="opening-ledger" aria-label="The family's gold loans">
          <div className="ledger-head">
            <h2>The family's gold loans</h2>
            <span className="ledger-meta">
              {count === 1 ? "1 loan" : `${count} loans`}, {rupees(view.cash)} cash
            </span>
          </div>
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
                  <th scope="row">
                    <span className="loan-key">{id}</span>
                  </th>
                  <td>
                    <div className="pledged-list">
                      {loan.items.map((j) => (
                        <span className="pledged" key={j.name}>
                          <JewelIcon name={j.name} />
                          <span>
                            {jewelName(j.name)} {rupees(j.value)}
                            {j.must_keep && ", must keep"}
                          </span>
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="num">{rupees(loan.owed)}</td>
                  <td className="num">
                    <span className={loan.short ? "ledger-badge is-short" : "ledger-badge is-room"}>
                      {loan.short ? `Short by ${rupees(loan.short)}` : `Room for ${rupees(loan.room)}`}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </aside>
      </div>
      {editing && <HouseholdForm view={view} busy={busy} send={send} done={() => setEditing(false)} />}
    </main>
  );
}

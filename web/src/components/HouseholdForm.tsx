import { useState, type FormEvent } from "react";
import type { Send } from "../App";
import type { Household, View } from "../api";

type Jewel = { name: string; value: string; must_keep: boolean };
type Loan = { owed: string; deadline: string; limit: string; jewels: Jewel[] };

const MOST = 10_000_000;
const noJewel: Jewel = { name: "", value: "", must_keep: false };
const noLoan: Loan = { owed: "", deadline: "14", limit: "", jewels: [noJewel] };

export default function HouseholdForm({ view, busy, send, done }: { view: View; busy: boolean; send: Send; done: () => void }) {
  const [cash, setCash] = useState(String(view.cash));
  const [loans, setLoans] = useState<Loan[]>(() =>
    Object.values(view.loans).map((l) => ({
      owed: String(l.owed),
      deadline: String(l.deadline),
      limit: String(l.limit),
      jewels: l.items.map((j) => ({ name: j.name, value: String(j.value), must_keep: j.must_keep })),
    })),
  );

  const setLoan = (i: number, part: Partial<Loan>) => setLoans(loans.map((l, k) => (k === i ? { ...l, ...part } : l)));
  const setJewel = (i: number, n: number, part: Partial<Jewel>) =>
    setLoan(i, { jewels: loans[i]!.jewels.map((j, k) => (k === n ? { ...j, ...part } : j)) });

  async function submit(e: FormEvent) {
    e.preventDefault();
    const body: Household = {
      cash: Number(cash),
      loans: loans.map((l) => ({
        owed: Number(l.owed),
        deadline: Number(l.deadline),
        limit: l.limit ? Number(l.limit) : null,
        jewels: l.jewels.map((j) => ({ name: j.name.trim(), value: Number(j.value), must_keep: j.must_keep })),
      })),
    };
    if (await send("/household", body, "PUT")) done();
  }

  const number = (label: string, value: string, set: (v: string) => void, min: number, max: number, required = true) => (
    <label>
      {label}
      <input type="number" inputMode="numeric" min={min} max={max} step={1} required={required} value={value} onChange={(e) => set(e.target.value)} />
    </label>
  );

  return (
    <form className="household" onSubmit={submit}>
      <h2>Change the loans</h2>
      <p>Amounts are in whole rupees. Leave the limit empty to use the usual one for the family's total.</p>
      {number("Cash the family has", cash, setCash, 0, MOST)}
      {loans.map((loan, i) => (
        <fieldset key={i}>
          <legend>Loan {"ABC"[i]}</legend>
          <div className="fields">
            {number("Owed", loan.owed, (owed) => setLoan(i, { owed }), 1, MOST)}
            {number("Working days left", loan.deadline, (deadline) => setLoan(i, { deadline }), 0, 365)}
            {number("Limit, % of gold value", loan.limit, (limit) => setLoan(i, { limit }), 1, 85, false)}
          </div>
          {loan.jewels.map((j, n) => (
            <div className="fields" key={n}>
              <label>
                Jewel
                <input required maxLength={30} value={j.name} onChange={(e) => setJewel(i, n, { name: e.target.value })} />
              </label>
              {number("Gold value", j.value, (value) => setJewel(i, n, { value }), 1, MOST)}
              <label className="check">
                <input type="checkbox" checked={j.must_keep} onChange={(e) => setJewel(i, n, { must_keep: e.target.checked })} />
                Must keep
              </label>
              {loan.jewels.length > 1 && (
                <button type="button" onClick={() => setLoan(i, { jewels: loan.jewels.filter((_, k) => k !== n) })}>
                  Remove<span className="hidden"> {j.name || "this jewel"}</span>
                </button>
              )}
            </div>
          ))}
          <div className="row">
            {loan.jewels.length < 3 && (
              <button type="button" onClick={() => setLoan(i, { jewels: [...loan.jewels, noJewel] })}>
                Add a jewel
              </button>
            )}
            {loans.length > 1 && (
              <button type="button" onClick={() => setLoans(loans.filter((_, k) => k !== i))}>
                Remove loan {"ABC"[i]}
              </button>
            )}
          </div>
        </fieldset>
      ))}
      <div className="row">
        {loans.length < 3 && (
          <button type="button" onClick={() => setLoans([...loans, noLoan])}>
            Add a loan
          </button>
        )}
        <button className="main" disabled={busy}>
          Use these loans
        </button>
      </div>
    </form>
  );
}

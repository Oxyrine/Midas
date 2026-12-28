import { useState } from "react";
import type { View } from "../api";
import { capital, CONDITION_STATE, conditionText, jewelName, loansText, NUMBER, rupees, STATUS } from "../words";
import { Rupees } from "./Midas";

const TONE: Partial<Record<View["status"], string>> = { ready_to_start: "state good", partly_fixed: "state bad" };

export default function PlanPane({ view }: { view: View }) {
  const { plan, plus, loans } = view;
  const fees = plus.filter((p) => p.topic.endsWith("_fee"));
  // what the last answer did to the figure
  const [seen, setSeen] = useState<{ now: number; was: number | null }>({ now: plan.cash_now, was: null });
  if (seen.now !== plan.cash_now) setSeen({ now: plan.cash_now, was: seen.now });
  return (
    <section className="plan" aria-labelledby="plan-title">
      <div className="cash-now">
        <h2 id="plan-title">
          Cash needed now <span className={TONE[view.status] ?? "state"}>{view.status === "estimate" && view.conditions.length > 0 ? "Estimate. A condition is still open" : STATUS[view.status]}</span>
        </h2>
        <p className="figure" aria-live="polite">
          <b key={plan.cash_now}>
            <Rupees n={plan.cash_now} />
          </b>
        </p>
        <div className="terms">
          {fees.map((p) => (
            <p key={p.loan + p.topic}>
              plus {loansText(view, [p.loan], "lender")}'s {NUMBER[p.topic]}
            </p>
          ))}
          <p>
            {seen.was !== null && `It was ${rupees(seen.was)}. `}{view.own ? "You have" : "The family has"} {rupees(view.cash)}.
          </p>
          {plan.unfixed.length > 0 && (
            <p className="bad-text">
              {capital(loansText(view, plan.unfixed))} {plan.unfixed.length === 1 ? "stays" : "stay"} short.
              {plan.cash_to_fix_all > plan.cash_now && ` Fixing every loan takes ${rupees(plan.cash_to_fix_all)}.`}
            </p>
          )}
        </div>
        {view.phase === "done" && view.letters.some((l) => !l.confirmed) && (
          <a className="button" href="#letters-title">
            Read the letters
          </a>
        )}
      </div>

      <div className="route">
        <h3>{view.own ? "What you would do" : view.status === "ready_to_start" ? "What the family does" : "What the family would do"}</h3>
        <ul>
          {plan.join && (
            <li>
              Combine {loansText(view, plan.join.takes)} into {loansText(view, [plan.join.to])}
            </li>
          )}
          {plan.close.map((id) => (
            <li key={id}>
              Close {loansText(view, [id])} for {rupees(loans[id]!.payoff)}
            </li>
          ))}
          {plan.moves
            .filter(([, from]) => !plan.join?.takes.includes(from))
            .map(([name, from, to]) => (
              <li key={name}>
                Move {jewelName(name)} from {loansText(view, [from])} to {loansText(view, [to])}
              </li>
            ))}
          {Object.entries(plan.pay).map(([id, n]) => (
            <li key={id}>
              Pay {rupees(n)} to {loansText(view, [id], "lender")}
            </li>
          ))}
          {!plan.join && !plan.close.length && !plan.moves.length && !Object.keys(plan.pay).length && <li>Nothing to pay or move</li>}
        </ul>
        {view.conditions.length > 0 && (
          <ul className="alert" aria-label="Settle this first">
            {view.conditions.map((c) => (
              <li key={c.loan + c.topic}>
                <b>{CONDITION_STATE[c.state]}.</b> {capital(loansText(view, [c.loan], "lender"))}: {conditionText(c.text)}.
              </li>
            ))}
          </ul>
        )}
        {view.own && (
          <p className="small">
            Worked out with a loan limit of {[...new Set(Object.values(loans).map((l) => `${l.limit}%`))].join(" and ")} of the gold's value. Your lender may use another.
          </p>
        )}
      </div>
    </section>
  );
}

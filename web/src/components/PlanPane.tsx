import { useState } from "react";
import type { View } from "../api";
import { jewelName, loansText, NUMBER, rupees, STATUS } from "../words";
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
          Cash needed now <span className={TONE[view.status] ?? "state"}>{STATUS[view.status]}</span>
        </h2>
        <p className="figure" aria-live="polite">
          <b key={plan.cash_now}>
            <Rupees n={plan.cash_now} />
          </b>
        </p>
        <div className="terms">
          {fees.map((p) => (
            <p key={p.loan + p.topic}>
              plus lender {p.loan}'s {NUMBER[p.topic]}
            </p>
          ))}
          <p>
            {seen.was !== null && `It was ${rupees(seen.was)}. `}The family has {rupees(view.cash)}.
          </p>
          {plan.unfixed.length > 0 && (
            <p className="bad-text">
              {loansText(plan.unfixed)} {plan.unfixed.length === 1 ? "stays" : "stay"} short.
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
        <h3>{view.status === "ready_to_start" ? "What the family does" : "What the family would do"}</h3>
        <ul>
          {plan.join && (
            <li>
              Combine {loansText(plan.join.takes, "loan")} into loan {plan.join.to}
            </li>
          )}
          {plan.close.map((id) => (
            <li key={id}>
              Close loan {id} for {rupees(loans[id]!.payoff)}
            </li>
          ))}
          {plan.moves
            .filter(([, from]) => !plan.join?.takes.includes(from))
            .map(([name, from, to]) => (
              <li key={name}>
                Move {jewelName(name)} from loan {from} to {to}
              </li>
            ))}
          {Object.entries(plan.pay).map(([id, n]) => (
            <li key={id}>
              Pay {rupees(n)} to lender {id}
            </li>
          ))}
          {!plan.join && !plan.close.length && !plan.moves.length && !Object.keys(plan.pay).length && <li>Nothing to pay or move</li>}
        </ul>
      </div>
    </section>
  );
}

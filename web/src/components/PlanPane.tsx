import type { View } from "../api";
import { isRupees, jewelName, loansText, NUMBER, rupees, STATUS } from "../words";

export default function PlanPane({ view }: { view: View }) {
  const { plan, plus, loans } = view;
  const fees = plus.filter((p) => p.topic.endsWith("_fee"));
  const closing = plus.filter((p) => p.topic === "payoff").map((p) => p.loan);
  const days = plus.filter((p) => !isRupees(p.topic));
  return (
    <section className="plan" aria-labelledby="plan-title">
      <h2 id="plan-title">Cash needed now</h2>
      <p className="cash-now" aria-live="polite">
        <b key={plan.cash_now}>{rupees(plan.cash_now)}</b>
        {fees.map((p) => (
          <span key={p.loan + p.topic}>
            plus lender {p.loan}'s {NUMBER[p.topic]}
          </span>
        ))}
        {closing.length > 0 && (
          <span>
            if {loansText(closing, "lender")} {closing.length === 1 ? "closes" : "close"} for what is owed
          </span>
        )}
      </p>
      <p>The family has {rupees(view.cash)}.</p>
      <p className={`status ${view.status}`}>{STATUS[view.status]}</p>
      {plan.unfixed.length > 0 && (
        <p>
          {loansText(plan.unfixed)} {plan.unfixed.length === 1 ? "stays" : "stay"} short.
          {plan.cash_to_fix_all > plan.cash_now && ` Fixing every loan takes ${rupees(plan.cash_to_fix_all)}.`}
        </p>
      )}

      <h3>The plan</h3>
      <ul className="steps">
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
              Move {jewelName(name)} from loan {from} to loan {to}
            </li>
          ))}
        {Object.entries(plan.pay).map(([id, n]) => (
          <li key={id}>
            Pay {rupees(n)} to lender {id}
          </li>
        ))}
        {!plan.join && !plan.close.length && !plan.moves.length && !Object.keys(plan.pay).length && <li>Nothing to pay or move</li>}
      </ul>
      {view.watch && <p className="watch">{view.watch}.</p>}
      {days.length > 0 && <p>Still unknown: {days.map((p) => `lender ${p.loan}'s ${NUMBER[p.topic]}`).join(", ")}.</p>}

      <h3>Why this step</h3>
      <p className="why">{view.why}</p>
    </section>
  );
}

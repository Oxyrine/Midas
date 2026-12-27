import type { View } from "../api";
import { isRupees, jewelName, loansText, NUMBER, rupees, STATUS } from "../words";
import { Rupees } from "./Midas";

const TONE: Partial<Record<View["status"], string>> = { ready_to_start: "tag good", partly_fixed: "tag bad" };

export default function PlanPane({ view }: { view: View }) {
  const { plan, plus, loans } = view;
  const fees = plus.filter((p) => p.topic.endsWith("_fee"));
  const closing = plus.filter((p) => p.topic === "payoff").map((p) => p.loan);
  const days = plus.filter((p) => !isRupees(p.topic));
  const toCheck = [
    ...(closing.length > 0 ? [`${loansText(closing, "Lender")} must close for what is owed`] : []),
    ...(view.watch ? [view.watch] : []),
    ...days.map((p) => `Lender ${p.loan}'s ${NUMBER[p.topic]}`),
  ];
  return (
    <section className="plan" aria-labelledby="plan-title">
      <div className="cash-now">
        <h2 id="plan-title">
          Cash needed now <span className={TONE[view.status] ?? "tag"}>{STATUS[view.status]}</span>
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
          <p>The family has {rupees(view.cash)}.</p>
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
        <h3>The plan</h3>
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

      {toCheck.length > 0 && (
        <div className="checks">
          <h3>Still to check</h3>
          <ul>
            {toCheck.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

import type { Trace, View } from "../api";
import { capital, jewelName, loansText, rupees } from "../words";
import Condition from "./Condition";

const PART: Record<Trace["parts"][number]["kind"], (view: View, loan: string) => string> = {
  pay: (view, loan) => `To ${loansText(view, [loan], "lender")}, towards the loan`,
  close: (view, loan) => `To close ${loansText(view, [loan])}`,
  release_fee: (view, loan) => `${capital(loansText(view, [loan], "lender"))}'s fee to free a jewel`,
  join_fee: (view, loan) => `${capital(loansText(view, [loan], "lender"))}'s fee to combine the loans`,
};

/** Why this plan and no other, then every sum behind it. The server worked all of it out. */
export default function Reasons({ view }: { view: View }) {
  const { trace, plan, own } = view;
  return (
    <section className="reasons" aria-labelledby="why-title">
      {view.explain.length > 0 && (
        <>
          <h2 id="why-title">Why this plan?</h2>
          <dl>
            {view.explain.map(({ title, text }) => (
              <div key={title}>
                <dt>{title}</dt>
                <dd>{text}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <details>
        <summary id={view.explain.length > 0 ? undefined : "why-title"}>How was this calculated?</summary>
        <div className="sums">
          <h3>What each loan may owe</h3>
          <ul>
            {trace.loans.map((l) => (
              <li key={l.loan}>
                <b>{capital(loansText(view, [l.loan]).replace(/^the /, ""))}</b>
                {l.closed ? (
                  <p>Paid off and closed for {rupees(l.owed)}.</p>
                ) : (
                  <p>
                    It would hold {l.items.map((j) => `${jewelName(j.name)} at ${rupees(j.value)}${j.from === "lender" ? " (the lender's value)" : ""}`).join(" and ")}
                    {l.items.length > 1 && `, ${rupees(l.gold)} in all`}. At {l.limit}% ({l.limit_assumed ? "assumed" : own ? "entered by you" : "made up for this family"}) it may owe up to {rupees(l.may_owe)}. It owes{" "}
                    {rupees(l.owed)}
                    {l.short === 0 ? ", so there is nothing to pay." : l.pay > 0 ? `, so ${rupees(l.pay)} must be paid.` : `, so it is short by ${rupees(l.short)}.`}
                  </p>
                )}
              </li>
            ))}
          </ul>
          <h3>What the cash is for</h3>
          <table>
            <tbody>
              {trace.parts.map((part) => (
                <tr key={part.kind + part.loan}>
                  <th scope="row">
                    {PART[part.kind](view, part.loan)}
                    {!part.known && (part.kind === "close" ? " (counted as what is owed, until the lender says)" : " (not known yet, so counted as nothing)")}
                  </th>
                  <td>{rupees(part.amount)}</td>
                </tr>
              ))}
              <tr>
                <th scope="row">Cash needed now</th>
                <td>
                  <b>{rupees(plan.cash_now)}</b>
                </td>
              </tr>
            </tbody>
          </table>
          {view.conditions.length > 0 && (
            <>
              <h3>Conditions the lenders set</h3>
              {view.conditions.map((c) => (
                <Condition key={c.loan + c.topic} view={view} of={c} named />
              ))}
            </>
          )}
          <h3>What can make a lender's sum different</h3>
          <ul className="rules">
            <li>
              A lender counts only the gold, without stones, at the lower of the last 30 days' average price and the day before's price. {own ? "Your" : "This family's"} values may be higher.
            </li>
            <li>If the interest is paid at the end of the loan, the limit applies to everything due at the end. Enter that as what is owed.</li>
            <li>
              The limits of 85%, 80% and 75% are for personal loans under <a href="https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12859" target="_blank" rel="noreferrer">RBI's 2025 directions</a>, by what one borrower owes in total. Older loans and business loans can follow other rules.
            </li>
            <li>Nobody who works in gold loans has checked these sums. Ask the lender for its own figures in writing.</li>
          </ul>
        </div>
      </details>
    </section>
  );
}

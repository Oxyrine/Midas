import { useLayoutEffect, useRef, type CSSProperties } from "react";
import type { View } from "../api";
import { ANSWER, jewelName, loansText, QUESTION, rupees } from "../words";

/** Slides a jewel from the tray it left to the tray it joined. */
function useSlide(key: string) {
  const board = useRef<HTMLElement>(null);
  const was = useRef(new Map<string, DOMRect>());
  useLayoutEffect(() => {
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const now = new Map<string, DOMRect>();
    board.current?.querySelectorAll<HTMLElement>("[data-jewel]").forEach((el) => {
      const to = el.getBoundingClientRect();
      const from = was.current.get(el.dataset.jewel!);
      now.set(el.dataset.jewel!, to);
      if (still || !from || Math.abs(from.top - to.top) < 40) return; // same tray
      el.animate([{ transform: `translate(${from.left - to.left}px, ${from.top - to.top}px)`, zIndex: 1 }, { transform: "none", zIndex: 1 }], {
        duration: 700,
        easing: "cubic-bezier(0.22, 1, 0.36, 1)",
      });
    });
    was.current = now;
  }, [key]);
  return board;
}

const wide = (n: number) => ({ "--size": n }) as CSSProperties;

export default function LoanBoard({ view }: { view: View }) {
  const { loans, plan, answers } = view;
  const board = useSlide(JSON.stringify([plan.moves, plan.close, plan.join]));
  const goesTo = new Map(plan.moves.map(([name, , to]) => [name, to]));
  const everyJewel = Object.entries(loans).flatMap(([from, l]) => l.items.map((j) => ({ ...j, from, at: goesTo.get(j.name) ?? from })));

  return (
    <section className="board" aria-labelledby="board-title" ref={board}>
      <h2 id="board-title">{view.status === "ready_to_start" ? "Where the gold goes" : "Where the gold would go, if they agree"}</h2>
      {Object.entries(loans).map(([id, loan]) => {
        const joined = plan.join?.takes.includes(id);
        const closed = plan.close.includes(id);
        const stays = plan.unfixed.includes(id);
        const cash = plan.pay[id];
        const covered = loan.short > 0 && !stays;
        const here = everyJewel.filter((j) => j.at === id);
        const gone = loan.items.filter((j) => goesTo.has(j.name));
        const state = joined
          ? `Moves into loan ${plan.join!.to}`
          : closed
            ? "Paid off and closed"
            : stays
              ? `Stays short by ${rupees(loan.short)}`
              : covered
                ? "Covered in this plan"
                : `Room for ${rupees(loan.room)}`;
        return (
          <article key={id} className={`loan${covered || joined ? " covered" : ""}${stays ? " short" : ""}${loan.room ? " spare" : ""}`}>
            <header>
              <h3>Loan {id}</h3>
              <span>
                owes {rupees(loan.owed)}, {loan.deadline} working days left
              </span>
              <strong>{state}</strong>
            </header>
            <div className="tray">
              {here.map((j) => (
                <div key={j.name} className={j.from === id ? "jewel" : "jewel moved"} data-jewel={j.name} style={wide(j.value)}>
                  <b>{jewelName(j.name)}</b>
                  <span>{rupees(j.value)}</span>
                  {j.must_keep && <span>Must keep</span>}
                  {j.from !== id && <span>from loan {j.from}</span>}
                  {closed && <span>back to Meena</span>}
                </div>
              ))}
              {gone.map((j) => (
                <div key={j.name} className="hole" style={wide(j.value)}>
                  {jewelName(j.name)} leaves
                </div>
              ))}
              {cash ? (
                <div className="cash" style={wide(cash)}>
                  <b>{rupees(cash)}</b>
                  <span>in cash</span>
                </div>
              ) : (
                stays && (
                  <div className="hole" style={wide(loan.short)}>
                    {rupees(loan.short)} short
                  </div>
                )
              )}
            </div>
            {answers.some((a) => a.loan === id) && (
              <ul className="said" aria-label={`What lender ${id} said`}>
                {answers
                  .filter((a) => a.loan === id)
                  .map((a) => (
                    <li key={a.topic} className={a.label}>
                      <span className="route">{QUESTION[a.topic]}</span> <b>{ANSWER[a.label]}</b>
                    </li>
                  ))}
              </ul>
            )}
          </article>
        );
      })}
      {plan.join && (
        <p className="joined">
          Loan {plan.join.to} would take over {loansText(plan.join.takes, "loan")}, and owe {rupees(plan.join.new_loan)}.
        </p>
      )}
    </section>
  );
}

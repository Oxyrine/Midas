import { useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import type { View } from "../api";
import { ANSWER, capital, CONDITION_STATE, conditionText, FIRM, isRupees, jewelName, loansText, NUMBER, QUESTION, rupees } from "../words";
import { JewelIcon } from "./Icons";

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

const wide = (part: number, whole: number) => ({ "--wide": `${(100 * part) / whole}%` }) as CSSProperties;

export default function LoanBoard({ view }: { view: View }) {
  const { loans, plan, answers, plus } = view;
  const [details, setDetails] = useState(false); // values, dates and past answers, for whoever wants them
  const closing = plus.filter((p) => p.topic === "payoff").map((p) => p.loan);
  const toCheck = [
    ...(closing.length > 0 ? [`${capital(loansText(view, closing, "lender"))} must close for what is owed`] : []),
    ...(view.watch ? [view.watch] : []),
    ...plus.filter((p) => !isRupees(p.topic)).map((p) => `${capital(loansText(view, [p.loan], "lender"))}'s ${NUMBER[p.topic]}`),
  ];
  const board = useSlide(JSON.stringify([plan.moves, plan.close, plan.join]));
  const goesTo = new Map(plan.moves.map(([name, , to]) => [name, to]));
  const everyJewel = Object.entries(loans).flatMap(([from, l]) => l.items.map((j) => ({ ...j, from, at: goesTo.get(j.name) ?? from })));
  const rows = Object.entries(loans).map(([id, loan]) => {
    const here = everyJewel.filter((j) => j.at === id);
    const gone = plan.join?.takes.includes(id) ? [] : loan.items.filter((j) => goesTo.has(j.name)); // a loan that joins another has no tray
    const cash = plan.pay[id] ?? 0;
    const lacks = !cash && plan.unfixed.includes(id) ? loan.short : 0;
    const length = [...here, ...gone].reduce((n, j) => n + j.value, cash + lacks); // for drawing only
    return { id, loan, here, gone, cash, lacks, length };
  });
  const longest = Math.max(...rows.map((r) => r.length));

  return (
    <section className="board" aria-labelledby="board-title" ref={board}>
      <header>
        <h2 id="board-title">{view.status === "ready_to_start" ? "Where the gold goes" : "Where the gold would go"}</h2>
        <button type="button" className="plain" aria-expanded={details} onClick={() => setDetails(!details)}>
          {details ? "Hide the details" : "Show the details"}
        </button>
      </header>
      {rows.map(({ id, loan, here, gone, cash, lacks }) => {
        const joined = plan.join?.takes.includes(id);
        const closed = plan.close.includes(id);
        const stays = plan.unfixed.includes(id);
        const covered = loan.short > 0 && !stays;
        const firm = loan.firm ? FIRM[loan.firm] : "";
        const agreed = loan.firm === "said" || loan.firm === "written"; // green only once a lender has said yes
        const state = joined
          ? `Would move into ${loansText(view, [plan.join!.to])}${firm}`
          : closed
            ? `Would be paid off and closed${firm}`
            : stays
              ? `Stays short by ${rupees(loan.short)}`
              : covered
                ? `Covered${firm}`
                : `Room for ${rupees(loan.room)}`;
        const said = answers.filter((a) => a.loan === id);
        return (
          <article key={id} className={agreed ? "loan covered" : "loan"}>
            <header>
              <h3>{capital(loan.name)} loan</h3>
              <p className={stays ? "state bad" : agreed ? "state good" : "state"}>{state}</p>
              {view.conditions.filter((c) => c.loan === id || c.holds.some((h) => h.loan === id)).map((c) => (
                <p className="small" key={c.loan + c.topic}>{CONDITION_STATE[c.state]} · {conditionText(c.text)}</p>
              ))}
              {details && (
                <p className="owes">
                  Owes {rupees(loan.owed)}, {loan.deadline} working {loan.deadline === 1 ? "day" : "days"} left
                </p>
              )}
            </header>
            {!joined && <div className="tray">
              {here.map((j) => (
                <div key={j.name} className="gold jewel" data-jewel={j.name} style={wide(j.value, longest)}>
                  <b>
                    <JewelIcon name={j.name} />
                    {jewelName(j.name)}
                  </b>
                  {(details || j.from !== id) && (
                    <span>
                      {[details && rupees(j.value), j.from !== id && `from ${loansText(view, [j.from])}`].filter(Boolean).join(" ")}
                      {details && j.must_keep && ", must keep"}
                    </span>
                  )}
                  {closed && <span>{view.own ? "back to you" : "back to Meena"}</span>}
                </div>
              ))}
              {gone.map((j) => (
                <div key={j.name} className="hole" style={wide(j.value, longest)}>
                  {jewelName(j.name)} leaves
                </div>
              ))}
              {cash > 0 && (
                <>
                  <div className="cash" style={wide(cash, longest)} />
                  <p>
                    <b>{rupees(cash)}</b> in cash
                  </p>
                </>
              )}
              {lacks > 0 && (
                <>
                  <div className="lacks" style={wide(lacks, longest)} />
                  <p className="bad-text">
                    <b>{rupees(lacks)}</b> short
                  </p>
                </>
              )}
            </div>}
            {details && said.length > 0 && (
              <ul className="said" aria-label={`What ${loansText(view, [id], "lender")} said`}>
                {said.map((a) => (
                  <li key={a.topic} className={a.label}>
                    <span className="asked">{QUESTION[a.topic]}</span> <b>{ANSWER[a.label]}</b>
                  </li>
                ))}
              </ul>
            )}
          </article>
        );
      })}
      {details && toCheck.length > 0 && (
        <div className="checks">
          <h3>Still to check</h3>
          <ul>
            {toCheck.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
      {details && plan.join && (
        <p>
          {capital(loansText(view, [plan.join.to]))} would take over {loansText(view, plan.join.takes)}, and owe {rupees(plan.join.new_loan)}.
        </p>
      )}
    </section>
  );
}

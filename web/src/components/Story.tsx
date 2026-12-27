import { useEffect, useRef, useState } from "react";
import type { View } from "../api";
import { openingLoad, type Load } from "../scale";
import { loansText, rupees } from "../words";
import { Caller, Scale } from "./Midas";

type Step = { title: string; text: string; load?: Load };
const COUNT = ["No", "One", "Two", "Three"];

/** The whole idea in four steps, about the family on this page. None when sharing the gold would not help them. */
export function storyOf(view: View): Step[] {
  const load = openingLoad(view);
  const { weights, room, together } = load;
  if (!weights.length || !room.length || together >= 1) return [];
  const { one_by_one, together: left } = view.opening;
  const loans = Object.entries(view.loans);
  const all = loans.flatMap(([loan, l]) => l.items.map(({ name, value }) => ({ loan, name, value })));
  const one = weights.length === 1;
  return [
    {
      title: "This family borrowed money and left its gold with the lenders",
      text: `There are ${COUNT[loans.length]!.toLowerCase()} loans. The family gets the gold back when it repays them.`,
      load: { weights: [], gold: all, room: [], apart: 0, together: -1 },
    },
    {
      title: one ? "One loan is now too big for its gold" : `${COUNT[weights.length]} loans are now too big for their gold`,
      text: `If nobody fixes ${one ? "it" : "them"}, the ${one ? "lender" : "lenders"} may sell the gold. Paying the extra on ${one ? "it" : "each loan"} takes ${rupees(one_by_one)}. The family has ${rupees(view.cash)}.`,
      load: { weights, gold: [], room: [], apart: 0, together: 1 },
    },
    {
      title: `${loansText(room.map((r) => r.loan))} ${room.length === 1 ? "has" : "have"} gold to spare`,
      text: `If that gold can help the other ${one ? "loan" : "loans"}, the family pays only ${left < 0 ? `${rupees(-left)}, plus any fees` : "the fees"} the lenders ask for.`,
      load,
    },
    {
      title: "The lenders must agree, so I call them and ask",
      text: "You pretend to be the lender. Press an answer, type one or say it, then watch the cash needed change. The lenders here are simulated, so you can't break anything.",
    },
  ];
}

/** Midas tells it himself, one step at a time, and acts each one out beside his words. */
export default function Story({ view, steps, busy, start, close }: { view: View; steps: Step[]; busy: boolean; start: () => void; close: () => void }) {
  const [at, setAt] = useState(0);
  const words = useRef<HTMLDivElement>(null);
  useEffect(() => {
    words.current?.focus({ preventScroll: true });
    scrollTo(0, 0);
  }, [at]);
  const { title, text, load } = steps[at]!;
  const last = at === steps.length - 1;
  return (
    <section className="stage story" aria-label="How Midas works">
      <div className="bubble" ref={words} tabIndex={-1}>
        <h1>{title}</h1>
        <p>{text}</p>
      </div>
      {load ? <Scale load={load} /> : <Caller lenders={Object.keys(view.loans)} />}
      <div className="row">
        {last ? (
          <button type="button" className="main big" disabled={busy} onClick={start}>
            Call the first lender
          </button>
        ) : (
          <button type="button" className="main big" onClick={() => setAt(at + 1)}>
            Next
          </button>
        )}
        {at > 0 && (
          <button type="button" className="big" onClick={() => setAt(at - 1)}>
            Back
          </button>
        )}
        <button type="button" className="plain" onClick={close}>
          Close
        </button>
        <span className="step">
          Step {at + 1} of {steps.length}
        </span>
      </div>
    </section>
  );
}

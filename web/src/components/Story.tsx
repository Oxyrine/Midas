import { useEffect, useState } from "react";
import type { View } from "../api";
import { openingLoad, type Load } from "../scale";
import { capital, loansText, rupees } from "../words";
import Stage from "./Stage";

type Step = { title: readonly [string, string]; text: string; load: Load; words?: [string, string] };
const EMPTY: Load = { weights: [], gold: [], room: [], apart: 0, together: 0 };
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
      title: ["This family borrowed money", "and left its gold with the lenders"],
      text: `There are ${COUNT[loans.length]!.toLowerCase()} loans. The family gets the gold back when it repays them.`,
      load: { weights: [], gold: all, room: [], apart: 0, together: -1 },
    },
    {
      title: one ? ["One loan is now", "too big for its gold"] : [`${COUNT[weights.length]} loans are now`, "too big for their gold"],
      text: `If nobody fixes ${one ? "it" : "them"}, the ${one ? "lender" : "lenders"} may sell the gold. Paying the extra on ${one ? "it" : "each loan"} takes ${rupees(one_by_one)}. The family has ${rupees(view.cash)}.`,
      load: { weights, gold: [], room: [], apart: 0, together: 1 },
    },
    {
      title: [`${capital(loansText(view, room.map((r) => r.loan)))} ${room.length === 1 ? "has" : "have"}`, "gold to spare"],
      text: `If that gold can help the other ${one ? "loan" : "loans"}, the family pays only ${left < 0 ? `${rupees(-left)}, plus any fees` : "the fees"} the lenders ask for.`,
      load,
    },
    {
      title: ["The lenders must agree,", "so I tell you what to ask"],
      text: "For your own loans, I give you the question for each lender in the language they speak. You tell me what they said, I redo the sums, and I write the letters for you to send.",
      load: EMPTY,
      words: ["No", "Yes"],
    },
  ];
}

/** Midas tells it himself, one step at a time, and acts each one out beside his words. */
export default function Story({ steps, busy, start, sample, close }: { steps: Step[]; busy: boolean; start: () => void; sample: () => void; close: () => void }) {
  const [at, setAt] = useState(0);
  useEffect(() => {
    document.querySelector<HTMLElement>(".tell h1")?.focus({ preventScroll: true });
    scrollTo(0, 0);
  }, [at]);
  const { title, text, load, words } = steps[at]!;
  const last = at === steps.length - 1;
  return (
    <Stage className="tell" load={load} title={title} words={words}>
      <p className="lead">{text}</p>
      <div className="row">
        {last ? (
          <button type="button" className="main big" disabled={busy} onClick={start}>
            Enter my loans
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
        {last && (
          <button type="button" className="plain" disabled={busy} onClick={sample}>
            Try this sample family
          </button>
        )}
        <button type="button" className="plain" onClick={close}>
          Close
        </button>
        <span className="step">
          Step {at + 1} of {steps.length}
        </span>
      </div>
    </Stage>
  );
}

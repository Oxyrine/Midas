import type { ReactNode } from "react";
import type { View } from "../api";
import { rupees } from "../words";
import { Bust, type Mood } from "./King";

/** Midas beside what he is saying. `needs` is the figure he ends on. */
export default function Midas({ mood, needs, children }: { mood: Mood; needs?: number; children: ReactNode }) {
  return (
    <div className="says">
      <Bust mood={mood} />
      <div>
        <p>{children}</p>
        {needs !== undefined && (
          <p className="card">
            <Rupees n={needs} /> needed now
          </p>
        )}
      </div>
    </div>
  );
}

/** What Midas has to say during the calls: who the visitor is now, and what to do next. He only repeats figures the server sent. */
export function Guide({ view, judge }: { view: View; judge: boolean }) {
  if (view.fallback) return <Midas mood="worried">Sorry, I missed that.</Midas>;
  switch (view.phase) {
    case "lender":
      return (
        <Midas mood="listen">
          You are lender {view.speaking_to} now. {judge ? "Try to break the plan." : "Give an answer and watch the cash needed change."}
        </Midas>
      );
    case "readback":
      return <Midas mood="explain">I say every number back, in case I heard it wrong. Did I get it right?</Midas>;
    case "accept":
      return <Midas mood="explain">Now you are Meena, from the family. If this number looks right, press Accept. I won't use it until you do.</Midas>;
    case "pause":
      return <Midas mood="explain">The lender is waiting. Now you are Meena, from the family. Should I carry on?</Midas>;
    case "done":
      return (
        <Midas mood="cheer" needs={view.plan.cash_now}>
          {view.plan.unfixed.length > 0
            ? "The calls are done. The family's cash can't fix every loan, so it can ask for more time on the rest."
            : "The calls are done. This is the least cash that keeps the gold, going by these answers."}
        </Midas>
      );
    default:
      return null;
  }
}

/** An amount in the headline font. */
export const Rupees = ({ n }: { n: number }) => (
  <span className="rupees">
    <span>₹</span>
    {rupees(n).slice(1)}
  </span>
);

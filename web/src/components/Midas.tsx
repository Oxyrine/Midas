import type { ReactNode } from "react";
import type { View } from "../api";
import { rupees } from "../words";
import { Bust, type Mood } from "./King";

/** Midas beside what he is saying. */
export default function Midas({ mood, children }: { mood: Mood; children: ReactNode }) {
  return (
    <div className="says">
      <Bust mood={mood} />
      <div>{children}</div>
    </div>
  );
}

export const moodOf = (view: View): Mood => (view.fallback ? "worried" : view.phase === "done" ? "cheer" : view.phase === "lender" ? "listen" : "explain");

/** Who the visitor is now, and what to do. He only repeats figures the server sent. */
export function role(view: View, judge: boolean): [title: string, hint: string] {
  switch (view.phase) {
    case "accept":
      return ["Now you are Meena", "She is from the family. Midas uses a number only after she accepts it."];
    case "pause":
      return ["Now you are Meena", "She is from the family. The lender waits while she decides."];
    case "done":
      return ["The calls are finished", view.plan.unfixed.length > 0 ? "The family's cash can't fix every loan, so it can ask for more time on the rest." : "This is the least cash that keeps the gold, going by these answers."];
    case "readback":
      return [`You are lender ${view.speaking_to}`, "Midas says every number back, in case it heard wrong."];
    default:
      return [`You are lender ${view.speaking_to}`, judge ? "Midas is calling about a family's gold loans. Try to break their plan." : "Midas is calling about a family's gold loans. Your answer changes their plan."];
  }
}

/** An amount in the headline font. */
export const Rupees = ({ n }: { n: number }) => (
  <span className="rupees">
    <span>₹</span>
    {rupees(n).slice(1)}
  </span>
);

import type { ReactNode } from "react";
import type { View } from "../api";
import { fill, screenOf } from "../screen";
import { loansText, rupees } from "../words";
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
  const lender = view.speaking_to === "meena" ? "" : loansText(view, [view.speaking_to], "lender");
  const t = screenOf(view);
  if (view.own)
    switch (view.phase) {
      case "accept":
        return [t.check, fill(t.check_hint, { number: t[view.waiting[0]!.topic] })];
      case "done":
        return view.next.action === "ask" || view.next.action === "get_detail"
          ? ["Your plan so far", "Some lenders still have to answer. Your plan is kept in this browser, so you can close the page and come back."]
          : view.answers.length + view.saved!.numbers.length + view.saved!.written.length === 0
            ? ["Your plan", "This is a sum from the figures you entered. No lender has agreed to it yet."]
          : ["Your plan", view.plan.unfixed.length > 0 ? "An estimate from what your lenders have said so far. The letters to send are ready."
              : view.status === "ready_to_start" ? "You marked every letter as confirmed. Check the papers once more before you pay or move anything."
              : "An estimate. It holds only if your lenders confirm it in writing."];
      default:
        return [fill(t.ask, { lender: view.loans[view.speaking_to]!.lender }), t.ask_hint];
    }
  switch (view.phase) {
    case "accept":
      return ["Now you are Meena", "She is from the family. Midas uses a number only after she accepts it."];
    case "pause":
      return ["Now you are Meena", "She is from the family. The lender waits while she decides."];
    case "done":
      return ["The calls are finished", view.plan.unfixed.length > 0 ? "The family's cash can't fix every loan, so it can ask for more time on the rest." : "This is an estimate. It holds only if the lenders confirm it in writing."];
    case "readback":
      return [`You are ${lender}`, "Midas says every number back, in case it heard wrong."];
    default:
      return [`You are ${lender}`, judge ? "Midas is calling about a family's gold loans. Try to break their plan." : "Midas is calling about a family's gold loans. Your answer changes their plan."];
  }
}

/** An amount in the headline font. */
export const Rupees = ({ n }: { n: number }) => (
  <span className="rupees">
    <span>₹</span>
    {rupees(n).slice(1)}
  </span>
);

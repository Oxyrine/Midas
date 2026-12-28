import type { Saved, View } from "./api";
import { isOpen, nextText } from "./words";

const KEPT = "midas-plan";
const ABOUT = "midas-plan-summary";

/** What the first screen says about a saved plan. It stays beside the plan, in this browser. */
export type Summary = { changed: string; cash_now: number; cash: number; lenders: number; letters: number; conditions: number; next: string };

function read<T>(key: string): T | null {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "null");
  } catch {
    return null;
  }
}

/** The visitor's own plan. It stays in this browser, because lenders take days and the server forgets within an hour. */
export const keptPlan = () => read<Saved>(KEPT);
export const keptSummary = () => read<Summary>(ABOUT);

export function keepPlan(view: View | null) {
  try {
    if (!view?.saved) return [KEPT, ABOUT].forEach((key) => localStorage.removeItem(key));
    const plan = JSON.stringify(view.saved);
    const changed = localStorage.getItem(KEPT) === plan ? keptSummary()?.changed : undefined; // opening a plan does not change it
    const owing = [...view.answers.filter((a) => a.label === "needs_approval" || a.label === "unclear"), ...view.plus, ...view.yeses.filter((y) => !y.said)];
    const about: Summary = {
      changed: changed ?? new Date().toISOString(),
      cash_now: view.plan.cash_now,
      cash: view.cash,
      lenders: new Set(owing.map((x) => x.loan)).size,
      letters: view.letters.filter((l) => !l.confirmed).length,
      conditions: view.conditions.filter(isOpen).length,
      next: nextText(view),
    };
    localStorage.setItem(KEPT, plan);
    localStorage.setItem(ABOUT, JSON.stringify(about));
  } catch {
    // a browser that keeps nothing still works until the page is closed
  }
}

/** The day a plan was last changed, when that was before today: interest has grown and working days have gone since. */
export function staleSince(about: Summary | null) {
  if (!about) return null;
  const then = new Date(about.changed);
  return then.toDateString() === new Date().toDateString() ? null : then.toLocaleDateString("en-GB", { day: "numeric", month: "long" });
}

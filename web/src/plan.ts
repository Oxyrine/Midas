import type { Saved } from "./api";

const KEPT = "midas-plan";

/** The visitor's own plan. It stays in this browser, because lenders take days and the server forgets within an hour. */
export function keptPlan(): Saved | null {
  try {
    return JSON.parse(localStorage.getItem(KEPT) ?? "null");
  } catch {
    return null;
  }
}

export function keepPlan(plan: Saved | null) {
  try {
    if (plan) localStorage.setItem(KEPT, JSON.stringify(plan));
    else localStorage.removeItem(KEPT);
  } catch {
    // a browser that keeps nothing still works until the page is closed
  }
}

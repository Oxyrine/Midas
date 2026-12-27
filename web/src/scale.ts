import type { View } from "./api";

/** What sits on the scale: iron for what the loans lack, gold for what could cover it. */
export type Load = {
  weights: { loan: string; amount: number }[];
  gold: { loan: string; name: string; value: number }[];
  room: { loan: string; amount: number }[];
  /** How far the beam hangs, for drawing only: 1 is hard towards the iron, 0 is level, below 0 is towards the gold. */
  apart: number;
  together: number;
};

const LEAST = 0.14; // a gap that is not zero must be seen

const MOST_SPARE = 0.5; // the empty pan rises on the headline's side, so it stops below the words

const lean = (n: number) => (n === 0 ? 0 : Math.sign(n) * Math.min(n > 0 ? 1 : MOST_SPARE, Math.max(LEAST, Math.abs(n))));

/** The opening screen: every loan alone, then all the gold counted together. */
export function openingLoad({ loans, opening }: Pick<View, "loans" | "opening">): Load {
  const all = Object.entries(loans);
  const weights = all.filter(([, l]) => l.short > 0).map(([loan, l]) => ({ loan, amount: l.short }));
  const roomy = all.filter(([, l]) => l.room > 0);
  const { one_by_one, together } = opening;
  return {
    weights,
    gold: roomy.flatMap(([loan, l]) => l.items.map(({ name, value }) => ({ loan, name, value }))),
    room: roomy.map(([loan, l]) => ({ loan, amount: l.room })),
    apart: one_by_one > 0 ? 1 : 0,
    together: lean(one_by_one > 0 ? -together / one_by_one : roomy.length ? -1 : 0),
  };
}

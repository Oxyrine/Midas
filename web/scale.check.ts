// node web/scale.check.ts
import assert from "node:assert/strict";
import { openingLoad } from "./src/scale.ts";

const loan = (short: number, room: number, ...names: string[]) => ({
  owed: 1, payoff: 1, limit: 85, deadline: 14, short, room, items: names.map((name) => ({ name, value: 30_000, must_keep: false })),
});

const demo = openingLoad({
  loans: { A: loan(22_500, 0, "necklace"), B: loan(9_000, 0, "chain"), C: loan(0, 31_000, "bangle1", "bangle2") },
  opening: { one_by_one: 31_500, together: -500 },
});
assert.deepEqual(demo.weights.map((w) => w.amount), [22_500, 9_000]);
assert.deepEqual(demo.gold.map((g) => g.name), ["bangle1", "bangle2"]);
assert.equal(demo.apart, 1);
assert.ok(demo.together > 0 && demo.together < 0.2, "₹500 short is nearly level, but not level");

const alone = openingLoad({ loans: { A: loan(5_000, 0, "ring") }, opening: { one_by_one: 5_000, together: -5_000 } });
assert.equal(alone.together, 1, "nothing can cover a lone loan, so the scale stays down");
assert.equal(alone.gold.length, 0);

const spare = openingLoad({ loans: { A: loan(5_000, 0, "ring"), B: loan(0, 9_000, "chain") }, opening: { one_by_one: 5_000, together: 4_000 } });
assert.ok(spare.together < 0, "more room than lack leans to the gold");

const fine = openingLoad({ loans: { A: loan(0, 9_000, "ring") }, opening: { one_by_one: 0, together: 9_000 } });
assert.equal(fine.weights.length, 0);
assert.equal(fine.apart, 0);
assert.equal(fine.together, -0.5, "gold to spare never lifts the empty pan into the headline");
console.log("scale: ok");

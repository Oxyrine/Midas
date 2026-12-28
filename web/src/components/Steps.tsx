import type { View } from "../api";

const STEPS = ["Loans", "Estimate", "Ask lenders", "Confirm", "Review"];

function stage(view: View) {
  if (view.phase === "start") return 1;
  if (view.phase !== "done" || view.next.action === "ask" || view.next.action === "get_detail") return 2;
  return view.status === "ready_to_start" ? 4 : 3;
}

/** How far somebody has got with their own loans. The first step opens the form again; the others follow from the answers. */
export default function Steps({ view, busy, edit }: { view: View | null; busy: boolean; edit?: () => void }) {
  const now = view ? stage(view) : 0;
  return (
    <nav className="steps green" aria-label="Your progress">
      <ol>
        {STEPS.map((name, i) => (
          <li key={name} className={i <= now ? "reached" : undefined} aria-current={i === now ? "step" : undefined}>
            {i === 0 && now > 0 ? (
              <button type="button" className="plain" disabled={busy} onClick={edit}>
                {name}
              </button>
            ) : (
              name
            )}
            {i < now && <span className="hidden"> (done)</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

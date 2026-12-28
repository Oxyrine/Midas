import { useEffect, useRef, useState, type ReactNode } from "react";
import { whatIf, type Preview, type Side, type Topic, type View } from "../api";
import { capital, jewelName, loansText, REFUSES, rupees } from "../words";

export type Asked = { loan: string; topic: Topic } | null;

/** What a lender's no would do to the plan. It is worked out on a copy, so looking changes nothing. */
export default function WhatIf({ view, asked, ask }: { view: View; asked: Asked; ask: (asked: Asked) => void }) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const result = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    setPreview(null);
    setError("");
    if (!asked) return;
    let alive = true;
    whatIf(view, asked.loan, asked.topic)
      .then((p) => alive && setPreview(p))
      .catch((e: unknown) => alive && setError(e instanceof Error ? e.message : "Midas could not work that out."));
    return () => {
      alive = false;
    };
  }, [view.id, view.step, asked]);
  useEffect(() => {
    if (preview) result.current?.focus(); // it may have been opened from the other side of the page
  }, [preview]);
  if (view.yeses.length === 0) return null;
  const who = (loan: string) => capital(loansText(view, [loan], "lender"));
  return (
    <section className="what-if" aria-labelledby="what-if-title">
      <h2 id="what-if-title">What changes if a lender says no?</h2>
      <div className="row" role="group" aria-labelledby="what-if-title">
        {view.yeses.map((y) => {
          const on = asked?.loan === y.loan && asked.topic === y.topic;
          return (
            <button key={y.loan + y.topic} type="button" aria-pressed={on} onClick={() => ask(on ? null : { loan: y.loan, topic: y.topic })}>
              {who(y.loan)} {REFUSES[y.topic]}
            </button>
          );
        })}
      </div>
      {asked && !preview && !error && (
        <p className="small" role="status">
          Working out the other plan
        </p>
      )}
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {asked && preview && (
        <div className="preview">
          <h3 ref={result} tabIndex={-1}>
            If {loansText(view, [preview.loan], "lender")} {REFUSES[preview.topic]}
          </h3>
          <p className="small">Preview. Nothing has changed in your plan.</p>
          <ul className="verdict">
            {preview.verdict.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <table>
            <thead>
              <tr>
                <td />
                <th scope="col">Plan now</th>
                <th scope="col">After a no</th>
              </tr>
            </thead>
            <tbody>
              <Row name="Loans covered" of={preview} show={(s) => `${s.covered} of ${s.of}`} />
              <Row name="Cash needed" of={preview} show={(s) => rupees(s.cash)} />
              <Row name="Gold that moves" of={preview} show={(s) => <Moves view={view} side={s} />} />
              <Row
                name="Working days"
                of={preview}
                show={(s) => (s.days ? `${s.days.needed} needed, ${s.days.left} left${s.days.assumed ? " (partly assumed)" : ""}` : "No gold to move")}
              />
            </tbody>
          </table>
          <p>
            <b>Then:</b> {preview.next}
          </p>
          <button type="button" onClick={() => ask(null)}>
            Close the preview
          </button>
        </div>
      )}
    </section>
  );
}

const Row = ({ name, of, show }: { name: string; of: Preview; show: (side: Side) => ReactNode }) => (
  <tr>
    <th scope="row">{name}</th>
    <td>{show(of.before)}</td>
    <td>{show(of.after)}</td>
  </tr>
);

const Moves = ({ view, side }: { view: View; side: Side }) =>
  side.moves.length === 0 ? (
    "None"
  ) : (
    <ul>
      {side.moves.map(([name, , to]) => (
        <li key={name}>
          {jewelName(name)} to {loansText(view, [to])}
        </li>
      ))}
    </ul>
  );

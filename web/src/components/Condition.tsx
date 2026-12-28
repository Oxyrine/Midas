import type { Condition as Of, View } from "../api";
import { capital, CONDITION, conditionText, isOpen, jewelsText, loansText } from "../words";

/** A lender's condition: how far it is settled, its words, and the gold that waits for it. */
export default function Condition({ view, of, named = false, loud = false }: { view: View; of: Of; named?: boolean; loud?: boolean }) {
  const open = isOpen(of);
  return (
    <p className={open && loud ? "alert" : open ? undefined : "small"}>
      <b>{CONDITION[of.state]}.</b> {named && `${capital(loansText(view, [of.loan], "lender"))}: `}
      {of.text || open ? conditionText(of.text) : "It never said what the condition was"}.
      {open && of.jewels.length > 0 && ` ${jewelsText(of.jewels)} must wait for this.`}
    </p>
  );
}

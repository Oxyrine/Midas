import type { ReactNode } from "react";
import type { View } from "../api";
import { rupees } from "../words";

export type Pose = "greet" | "listen" | "explain" | "cheer" | "worried";

/** How the raised wing and the head sit in each pose: degrees at the shoulder and at the neck. */
const POSE: Record<Pose, { wing: number; head: number; open?: boolean }> = {
  greet: { wing: 120, head: -4 },
  listen: { wing: 0, head: 14 },
  explain: { wing: 70, head: 0, open: true },
  cheer: { wing: 145, head: -10, open: true },
  worried: { wing: -8, head: 20 },
};

/** A rose-ringed parakeet, the kind that picks cards for a Tamil street fortune-teller. It is Midas, so it says "I". */
function Bird({ pose }: { pose: Pose }) {
  const { wing, head, open } = POSE[pose];
  return (
    <svg className="bird" viewBox="0 0 120 132" aria-hidden="true" focusable="false">
      {/* tail, perch and feet */}
      <path d="M44 92 L14 129 L26 130 L58 100 Z" fill="#1d6b3a" />
      <path d="M50 96 L32 131 L42 131 L64 102 Z" fill="#2f8f4e" />
      <rect x="24" y="111" width="86" height="7" rx="3.5" fill="#0b1325" />
      <path d="M60 104v9M74 104v9" stroke="#d9664a" strokeWidth="5" strokeLinecap="round" />
      {/* body and belly */}
      <path d="M68 42C94 48 100 78 88 96C76 113 50 112 42 94C34 74 42 46 68 42Z" fill="#35a05a" />
      <path d="M82 58C94 72 92 94 78 103C70 92 70 72 82 58Z" fill="#8fce7a" />
      <g style={{ transform: `rotate(${head}deg)`, transformOrigin: "70px 52px" }}>
        <circle cx="72" cy="34" r="25" fill="#3fae63" />
        <path d="M49 44C58 56 80 60 94 47" fill="none" stroke="#0b1325" strokeWidth="3.5" strokeLinecap="round" />
        <path d="M51 49C61 61 81 63 92 53" fill="none" stroke="#e58a9b" strokeWidth="3" strokeLinecap="round" />
        <path d="M91 25C106 24 113 36 103 50C102 42 97 39 89 39Z" fill="#d8432f" />
        {open && <path d="M90 42C97 43 100 46 98 52C93 51 89 48 90 42Z" fill="#a52e1f" />}
        <circle cx="79" cy="28" r="6.5" fill="#fff" />
        <circle cx="80.5" cy="28.5" r="3.6" fill="#0b1325" />
        <circle cx="81.8" cy="27" r="1.2" fill="#fff" />
        {pose === "worried" && <path d="M70 19L86 17" stroke="#0b1325" strokeWidth="3" strokeLinecap="round" />}
      </g>
      <g style={{ transform: `rotate(${wing}deg)`, transformOrigin: "60px 62px" }}>
        <path d="M58 54C76 60 74 86 48 104C40 86 42 62 58 54Z" fill="#23804a" />
        <path d="M54 72C60 80 57 92 49 102" fill="none" stroke="#16633a" strokeWidth="3" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** The parrot with what it is saying. `card` is the slip it holds out at the end. */
export default function Parrot({ pose, card, children }: { pose: Pose; card?: string; children: ReactNode }) {
  return (
    <div className="parrot">
      <Bird pose={pose} />
      <div className="bubble">
        <p>{children}</p>
        {card && <p className="fortune">{card}</p>}
      </div>
    </div>
  );
}

/** What the parrot has to say during the calls. It only repeats figures the server sent. */
export function Guide({ view, judge }: { view: View; judge: boolean }) {
  if (view.fallback) return <Parrot pose="worried">I didn't catch that. Press what you meant, or say it again.</Parrot>;
  switch (view.phase) {
    case "lender":
      return (
        <Parrot pose="listen">
          {judge
            ? `You're lender ${view.speaking_to} now. Say yes, no or name a fee, and watch the plan.`
            : `I'm on the line with lender ${view.speaking_to}. You answer for them.`}
        </Parrot>
      );
    case "readback":
      return <Parrot pose="explain">I repeat every amount before I use it.</Parrot>;
    case "accept":
      return <Parrot pose="explain">Meena, check this number. Nothing counts until you accept it.</Parrot>;
    case "pause":
      return <Parrot pose="explain">I'm telling Meena what changed, in Tamil. She decides.</Parrot>;
    case "done":
      return (
        <Parrot pose="cheer" card={`${rupees(view.plan.cash_now)} needed now`}>
          Done.
        </Parrot>
      );
    default:
      return null;
  }
}

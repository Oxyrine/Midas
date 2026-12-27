import type { LetterLanguage } from "../api";
import { htmlLang, ownName } from "../words";

type Props = { all: LetterLanguage[]; chosen?: string; labelledBy: string; pick: (code: string) => void };

/** Every letter language, each in its own script. */
export default function Languages({ all, chosen, labelledBy, pick }: Props) {
  return (
    <div className="languages" role="group" aria-labelledby={labelledBy}>
      {all.map((l) => (
        <button key={l.code} type="button" aria-pressed={chosen === undefined ? undefined : l.code === chosen} title={l.name} onClick={() => pick(l.code)}>
          <span lang={htmlLang(l.code)}>{ownName(l)}</span>
          <span className="hidden">{l.name}</span>
        </button>
      ))}
    </div>
  );
}

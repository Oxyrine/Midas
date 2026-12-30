import lines from "../../data/lines.json";
import type { Condition, Label, Line, Loan, Topic, View } from "./api";
import { ENGLISH, fill, type Screen } from "./screen";

const indian = new Intl.NumberFormat("en-IN");

export const rupees = (n: number) => `₹${indian.format(n)}`;

/** bangle2 is shown as Bangle 2 */
export const jewelName = (name: string) => name.charAt(0).toUpperCase() + name.slice(1).replace(/([^\d\s])(\d+)$/, "$1 $2");

export const isRupees = (topic: Topic) => topic === "payoff" || topic.endsWith("_fee");

export const QUESTION: Partial<Record<Topic, string>> = {
  joins: "Combine the family's loans",
  takes: "Take an extra jewel",
  frees: "Free one jewel",
};

/** The no to each question, as a button. */
export const REFUSES: Partial<Record<Topic, string>> = {
  joins: "won't combine the loans",
  takes: "won't take the extra jewel",
  frees: "won't free a jewel",
};

export const NUMBER: Partial<Record<Topic, string>> = {
  payoff: "amount to close the loan",
  release_fee: "fee to free a jewel",
  join_fee: "fee to combine the loans",
  release_days: "days to return a jewel",
  intake_days: "days to test a jewel",
};

export const ANSWER: Record<Label, string> = {
  yes: "Yes",
  yes_if: "Yes, with a condition",
  needs_approval: "Must ask a manager",
  no: "Refused",
  unclear: "No clear answer",
};

export const STATUS: Record<View["status"], string> = {
  estimate: "Estimate",
  waiting_for_manager: "Waiting for manager",
  partly_fixed: "Estimate. Some gold stays at risk",
  ready_to_start: "Ready to start",
};

/** What still stands between a loan and its part of the plan. */
export const FIRM: Record<NonNullable<Loan["firm"]>, string> = {
  hoped: " if agreed",
  condition: ", if a condition is met",
  said: ", but not in writing yet",
  written: ". You marked it confirmed",
};

/** How far a lender's condition is settled. */
export const CONDITION: Record<Condition["state"], string> = {
  unknown: "Awaiting lender details",
  pending: "Pending condition",
  said: "Awaiting written confirmation",
  written: "Confirmed by you",
  refused: "Refused, plan redone",
};

export const isOpen = (c: Condition) => c.state === "unknown" || c.state === "pending";

/** A condition in the lender's own words, or in English when they are one of the example answers. */
export function conditionText(text: string | null) {
  if (!text) return "Ask what the condition is";
  const words = lines.demo.find((x) => x.say.includes(text))?.meaning ?? text;
  return `“${words.replace(/[.\s]+$/, "")}”`;
}

/** What nobody has told Midas, so it counted on something usual. One line for each figure, with the loans it is about. */
export function assumedText(view: View): string[] {
  const { assumed } = view.trace;
  const same = [...new Set(assumed.map((a) => `${a.topic} ${a.value}`))].map((key) => assumed.filter((a) => `${a.topic} ${a.value}` === key));
  return same.map((group) => {
    const { topic, value } = group[0]!;
    const ids = group.map((a) => a.loan);
    const days = `${value} working ${value === 1 ? "day" : "days"}`;
    switch (topic) {
      case "limit":
        return `A limit of ${value}% of the gold's value on ${loansText(view, ids)}`;
      case "deadline":
        return `${days} left to pay ${loansText(view, ids)}`;
      case "release_days":
        return `${days} for ${loansText(view, ids, "lender")} to return a jewel`;
      case "intake_days":
        return `${days} for ${loansText(view, ids, "lender")} to test a jewel`;
      default:
        return `Closing ${loansText(view, ids)} costs what is owed on ${ids.length === 1 ? "it" : "them"}`;
    }
  });
}

/** What Midas took from somebody's words. */
export const understoodText = (heard: NonNullable<View["heard"]>, t: Screen) =>
  heard.understood.map((u) => (u.label ? `${t[u.topic].toLowerCase()}: ${t[u.label].toLowerCase()}` : `${t[u.topic]}: ${amountText(u.topic, u.amount!, t)}`)).join("; ");

/** Which answers an edit made out of date, one line for each lender. */
export const againText = (view: View) =>
  [...new Set(view.again.map((a) => a.loan))].map(
    (loan) => `${capital(loansText(view, [loan], "lender"))}: ${new Intl.ListFormat("en-GB").format(view.again.filter((a) => a.loan === loan).map((a) => (QUESTION[a.topic] ?? NUMBER[a.topic]!).toLowerCase()))}`,
  );

/** The one thing to do next with a plan of the visitor's own. */
export function nextText(view: View) {
  const { action, loan } = view.next;
  const lender = loan && loansText(view, [loan], "lender");
  if (view.phase === "start") return view.opening.one_by_one > 0 ? "See what to ask first" : "Nothing to pay now";
  if (action === "ask" || action === "get_detail" || action === "follow_up") return `Ask ${lender}`;
  if (action === "get_written") return `Get ${lender}'s answer in writing`;
  return view.status === "ready_to_start" ? "Check the papers once more before you pay or move anything" : "Hear from the lenders that still have to answer";
}

export const jewelsText = (names: string[]) => new Intl.ListFormat("en-GB").format(names.map(jewelName));

export const amountText = (topic: Topic, n: number, t: Screen = ENGLISH) => (isRupees(topic) ? rupees(n) : n === 1 ? t.one_day : fill(t.days, { n }));

export const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1);

/** "the bangle loan", "the chain and necklace lenders": people know a loan by the gold it holds. */
export const loansText = ({ loans }: Pick<View, "loans">, ids: string[], word: "loan" | "lender" = "loan") =>
  `the ${new Intl.ListFormat("en-GB").format(ids.map((id) => loans[id]!.name))} ${word}${ids.length === 1 ? "" : "s"}`;

/** The code a browser knows: everything before the dash, except that it calls Odia "or". */
export const htmlLang = (code: string) => (code === "od-IN" ? "or" : code.split("-")[0]);

/** Each language as its own readers write it. */
const OWN_NAMES: Record<string, string> = {
  "ta-IN": "தமிழ்",
  "hi-IN": "हिन्दी",
  "te-IN": "తెలుగు",
  "kn-IN": "ಕನ್ನಡ",
  "ml-IN": "മലയാളം",
  "mr-IN": "मराठी",
  "bn-IN": "বাংলা",
  "gu-IN": "ગુજરાતી",
  "pa-IN": "ਪੰਜਾਬੀ",
  "od-IN": "ଓଡ଼ିଆ",
};
/** What Midas can talk in, for the form. Letters come in all but English. */
export const LANGUAGES: [code: string, own: string, english: string][] = [
  ["en-IN", "English", "English"],
  ...Object.entries(OWN_NAMES).map(([code, own]): [string, string, string] => [code, own, new Intl.DisplayNames("en", { type: "language" }).of(htmlLang(code)!)!]),
];

export const ownName = (language: { code: string; name: string }) => OWN_NAMES[language.code] ?? language.name;

/** So the right voice and letters are used. Midas speaks Hindi in Roman letters. */
export function langOf(line: Pick<Line, "text" | "language">) {
  if (/[\u0B80-\u0BFF]/.test(line.text)) return "ta";
  if (/[\u0900-\u097F]/.test(line.text)) return line.language === "mr-IN" ? "mr" : "hi";
  if (line.language === "hi-IN") return "hi-Latn";
  return line.language && htmlLang(line.language);
}

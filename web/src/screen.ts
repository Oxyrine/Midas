import type { View } from "./api";
import english from "../../data/languages/en-IN.json";

/** The words on the answer screen. data/languages/en-IN.json is the list; every other language has the same keys. */
export type Screen = typeof english.screen;
export const ENGLISH: Screen = english.screen;

const files = import.meta.glob<Screen>("../../data/languages/*.json", { eager: true, import: "screen" });

/** In the visitor's own language with their own loans. The sample family's screen is always in English. */
export const screenOf = (view: Pick<View, "own" | "language">): Screen => (view.own && files[`../../data/languages/${view.language}.json`]) || ENGLISH;

export const fill = (line: string, blanks: Record<string, string | number>) => line.replace(/\{(\w+)\}/g, (_, name: string) => String(blanks[name]));

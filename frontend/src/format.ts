// Text formatting only (number -> string). No financial calculation happens here.
// The language is set by i18n.tsx (setFormatLang) before the screens re-render.

export type Lang = "en" | "ru" | "kk";

const NBSP = " "; // non-breaking space: "245 045 ₸" never splits across lines

const UNITS = {
  en: { trn: "trn", bn: "bn", m: "m", pp: "pp", start: "the start",
        months: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] },
  ru: { trn: "трлн", bn: "млрд", m: "млн", pp: "п.п.", start: "начало",
        months: ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"] },
  kk: { trn: "трлн", bn: "млрд", m: "млн", pp: "п.т.", start: "басы",
        months: ["қаң", "ақп", "нау", "сәу", "мам", "мау", "шіл", "там", "қыр", "қаз", "қар", "жел"] },
};

let U = UNITS.en;
export function setFormatLang(l: Lang) { U = UNITS[l]; }

/** Integer / fixed-digit number with thin-space thousands grouping (same in every language). */
export const grouped = (v: number, digits = 0) =>
  v.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits })
    .replace(/,/g, NBSP).replace(/^-/, "−");

export const kzt = (v: number | null | undefined, digits = 0) =>
  v == null ? "—" : `${grouped(v, digits)}${NBSP}₸`;

export const kztShort = (v: number | null | undefined) => {
  if (v == null) return "—";
  const a = Math.abs(v);
  if (a >= 1e12) return `${(v / 1e12).toFixed(1)}${NBSP}${U.trn}${NBSP}₸`;
  if (a >= 1e9) return `${(v / 1e9).toFixed(1)}${NBSP}${U.bn}${NBSP}₸`;
  if (a >= 1e6) return `${(v / 1e6).toFixed(2)}${NBSP}${U.m}${NBSP}₸`;
  return kzt(v);
};

export const pct = (v: number | null | undefined, digits = 1, sign = false) =>
  v == null ? "—" : `${sign && v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(digits)}%`;

export const pp = (v: number | null | undefined, digits = 2) =>
  v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(digits)}${NBSP}${U.pp}`;

export const num = (v: number | null | undefined, digits = 2, sign = false) =>
  v == null ? "—" : `${sign && v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(digits)}`;

export const month = (p: string | null | undefined) => {
  if (!p) return U.start;
  const [y, m] = p.split("-");
  return `${U.months[Number(m) - 1]} ${y}`;
};
export const monthShort = (p: string) => {
  const [y, m] = p.split("-");
  return `${U.months[Number(m) - 1]} ’${y.slice(2)}`;
};

/** A share typed in percent (40, 33.33) -> "40%", "33.3%". */
export const share = (v: number | null | undefined) =>
  v == null ? "—" : `${v.toFixed(1).replace(/\.0$/, "")}%`;

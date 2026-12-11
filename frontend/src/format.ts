// Text formatting only (number -> string). No financial calculation happens here.
// The language is set by i18n.tsx (setFormatLang) before the screens re-render.

export type Lang = "en" | "ru" | "kk";

const NBSP = " "; // non-breaking space: "245 045 ₸" never splits across lines

const UNITS = {
  en: { trn: "trn", bn: "bn", m: "m", k: "k", pp: "pp", start: "the start", dec: ".",
        months: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] },
  ru: { trn: "трлн", bn: "млрд", m: "млн", k: "тыс.", pp: "п.п.", start: "начало", dec: ",",
        months: ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"] },
  kk: { trn: "трлн", bn: "млрд", m: "млн", k: "мың", pp: "п.т.", start: "басы", dec: ",",
        months: ["қаң", "ақп", "нау", "сәу", "мам", "мау", "шіл", "там", "қыр", "қаз", "қар", "жел"] },
};

let U = UNITS.en;
export function setFormatLang(l: Lang) { U = UNITS[l]; }

/** "12.5" -> "12,5" in Russian and Kazakh. */
const dec = (s: string) => s.replace(".", U.dec);
/** Up to `digits` decimals, trailing zeros dropped: 60.00 -> "60", 5.20 -> "5,2". */
const trim = (v: number, digits: number) => dec(String(parseFloat(v.toFixed(digits))));

/** Integer / fixed-digit number with thin-space thousands grouping (decimal comma in RU/KZ). */
export const grouped = (v: number, digits = 0) =>
  dec(v.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits }).replace(/,/g, NBSP))
    .replace(/^-/, "−");

export const kzt = (v: number | null | undefined, digits = 0) =>
  v == null ? "—" : `${grouped(v, digits)}${NBSP}₸`;

/** Short amount: "5,2 млн ₸", "60 млн ₸", "1,3 трлн ₸". */
export const kztShort = (v: number | null | undefined) => {
  if (v == null) return "—";
  const a = Math.abs(v), sign = v < 0 ? "−" : "";
  if (a >= 1e12) return `${sign}${trim(a / 1e12, 1)}${NBSP}${U.trn}${NBSP}₸`;
  if (a >= 1e9) return `${sign}${trim(a / 1e9, 1)}${NBSP}${U.bn}${NBSP}₸`;
  if (a >= 1e6) return `${sign}${trim(a / 1e6, 2)}${NBSP}${U.m}${NBSP}₸`;
  return kzt(v);
};

/** Chart axis: the shortest readable amount, no currency sign ("5,2 млн", "950 тыс."). */
export const kztAxis = (v: number) => {
  const a = Math.abs(v), sign = v < 0 ? "−" : "";
  if (a >= 1e9) return `${sign}${trim(a / 1e9, 1)}${NBSP}${U.bn}`;
  if (a >= 1e6) return `${sign}${trim(a / 1e6, 2)}${NBSP}${U.m}`;
  if (a >= 1e3) return `${sign}${trim(a / 1e3, 0)}${NBSP}${U.k}`;
  return `${sign}${trim(a, 0)}`;
};

export const pct = (v: number | null | undefined, digits = 1, sign = false) =>
  v == null ? "—" : `${sign && v > 0 ? "+" : v < 0 ? "−" : ""}${dec(Math.abs(v * 100).toFixed(digits))}%`;

export const pp = (v: number | null | undefined, digits = 2) =>
  v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${dec(Math.abs(v * 100).toFixed(digits))}${NBSP}${U.pp}`;

export const num = (v: number | null | undefined, digits = 2, sign = false) =>
  v == null ? "—" : `${sign && v > 0 ? "+" : v < 0 ? "−" : ""}${dec(Math.abs(v).toFixed(digits))}`;

export const month = (p: string | null | undefined) => {
  if (!p) return U.start;
  const [y, m] = p.split("-");
  return `${U.months[Number(m) - 1]} ${y}`;
};
export const monthShort = (p: string) => {
  const [y, m] = p.split("-");
  return `${U.months[Number(m) - 1]} ’${y.slice(2)}`;
};

/** A calendar day in one format everywhere: "2026-11-18" -> "18 ноя 2026" (anything else is returned as is). */
export const day = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return m ? `${Number(m[3])} ${U.months[Number(m[2]) - 1]} ${m[1]}` : iso;
};

/** A share typed in percent (40, 33.33) -> "40%", "33,3%". */
export const share = (v: number | null | undefined) =>
  v == null ? "—" : `${trim(v, 1)}%`;

/** Plain caption of an annual volatility (DESIGN_SPEC §6, DECISIONS #65): a display label, not a rule.
 * < 3% "slightly", 3–3.5% "moderately", > 3.5% "more noticeably". */
export const swingLevel = (vol: number | null | undefined) =>
  vol == null ? null : vol < 0.03 ? "low" : vol <= 0.035 ? "mid" : "high";

/** Word for the risk share s ∈ [0, 1] on the "calmest — highest return" scale (display only). */
export const riskLevel = (s: number | null | undefined) =>
  s == null ? null : s < 1 / 3 ? "low" : s < 2 / 3 ? "mid" : "high";

/** A portfolio weight as a percent with at most 2 decimals and no trailing zeros: 0.4 -> "40%", 0.2625 -> "26,25%". */
export const wpct = (w: number | null | undefined) => (w == null ? "—" : `${trim(w * 100, 2)}%`);

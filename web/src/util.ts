export const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
/** A colour made full and dark enough to stand out on a pale map. */
export const strong = (c: number[]) => { const m = (c[0] + c[1] + c[2]) / 3, d = c.map((v) => Math.max(0, Math.min(255, m + 2 * (v - m)))), k = Math.min(1, 105 / (0.3 * d[0] + 0.6 * d[1] + 0.1 * d[2])); return d.map((v) => v * k); };
export const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
export const fmt = (v: number, d = 0) => (Object.is(+v.toFixed(d), -0) ? 0 : v).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });
export const sum = (v: number[]) => v.reduce((a, b) => a + b, 0);
export const dice = () => 1 + ((Math.random() * 99999) | 0);
export const area = (r: number) => (Math.PI * r ** 2) / 1e4; // hectares

const LET = "ABCDEFGHJKLMNOPQRSTUVWXYZ";
/** The 10 km square of the British grid, from its column and row. */
export function toRef(e: number, n: number) {
  const c = ((e / 10) | 0) + 10, r = 19 - ((n / 10) | 0);
  return LET[((r / 5) | 0) * 5 + (((c / 5) | 0) % 5)] + LET[(r % 5) * 5 + (c % 5)] + (e % 10) + (n % 10);
}
/** A year before 1950 as a date. */
export const words = (bp: number) => { const y = 1950 - bp; return y > 0 ? `AD ${y}` : `${fmt(1 - y)} BC`; };
const LONG = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
/** A day counted from the first of January of any year, as a date. */
export const date = (day: number) => { let d = day % 365, m = 0; while (d >= LONG[m]) d -= LONG[m++]; return `${d + 1} ${MONTH[m]}`; };

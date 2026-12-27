// What the server says of a world beside itself without deer.
export type Beside = { year: number; deer: number; held: number; nx: number; ny: number; land_km2: number; fenced_ha: number; rows: Record<string, number>[]; maps: string[] };
export const unpack = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

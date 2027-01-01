export type XY = [number, number];
export type River = { n?: string; km: number; lake?: boolean; q?: number; w?: number; p: number[] };
export type Around = { nx: number; ny: number; x: number; y: number; elev: Float32Array; land: Uint8Array };
export type Show = { rivers: boolean; names: boolean; contours: boolean; relief: boolean; cells: boolean; deer?: boolean };
/** Draws the map. Positions are metres from the north-west corner. */
export class Atlas {
  constructor(gl: HTMLCanvasElement, top: HTMLCanvasElement);
  el: HTMLCanvasElement; moving: boolean;
  W: number; H: number; cam: { x: number; y: number; s: number };
  show: Show; mode: number; fade: { uCover: number; uTree: number }; fell: number; crown: number; origin?: XY; around?: Around;
  marks: (x: CanvasRenderingContext2D) => void;
  world(w: { nx: number; ny: number; cell: number; elev: Float32Array; land: Uint8Array; around?: Around; rivers?: River[]; names?: unknown[]; origin?: XY }): void;
  put(name: string, w: number, h: number, kind: string, data: ArrayBufferView, smooth: boolean): void;
  next(name: string, w: number, h: number, kind: string, data: ArrayBufferView, smooth: boolean): void;
  made?: Parameters<Atlas["world"]>[0]; twin?: Atlas | null; drew?: unknown; lit?: number;
  follow(lead: Atlas): void; leave(): void; free(): void; keep(): void;
  fit(): void; zoom(f: number, px: number, py: number): void; clamp(): void; draw(): void;
  toMap(px: number, py: number): XY; toPx(x: number, y: number): XY;
  riverAt(px: number, py: number): River | null;
  cellAt(px: number, py: number): { x: number; y: number; mx: number; my: number } | null;
}

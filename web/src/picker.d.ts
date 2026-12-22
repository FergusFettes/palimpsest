export type Box = [number, number, number, number];
export type Pin = { n: string; x: number; y: number };
/** The map of Britain for choosing a place. Positions are metres on the British grid. */
export class Picker {
  constructor(el: HTMLCanvasElement);
  box: Box; pin: Pin | null; cell: number; fixed: boolean; img?: HTMLCanvasElement; changed: () => void;
  load(h: { nx: number; ny: number; x0: number; y1: number }, z: Uint16Array, land: Uint8Array): void;
  fit(): void; look(): void; draw(): void; centre(x: number, y: number): void; size(w: number, h: number): void;
}

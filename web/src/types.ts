export type Edge = "north" | "east" | "south" | "west";
export type Opened = { title: string; bp: number; coarse: number; void: number; of: number };
export type Drift = { around?: boolean; native?: "" | "today"; edges: Edge[]; amount: Record<string, number>; mix: Record<string, number> };
export type Knob = { part: string; key: string; label: string; min: number; max: number; step: number; value: number; unit: string };
export type Note = { what: string; status: string; text: string };
export type Tool = { kind: string; per_ha: number };
export type Habitat = { name: string; label: string; share: number };
export type Settings = { browsing?: string; floor?: string; wolves?: string; opened?: { history?: string; bp?: number }; world: string; name: string; seed: number; precision: string; begins?: number; past?: number | null; versions: Record<string, string> };

/** What a world says about itself when it is opened. */
export type Head = {
  kind: string; preset?: string | null; nx: number; ny: number; cell_m: number; packets: number; size: string; settings: Settings;
  detail: { labels: string[]; colours: string[]; per: number };
  layers: { key: string; type: string; label: string; unit: string; per: number; max: number; group?: string; ramp?: string; none?: number; text?: string }[];
  stops?: { label: string; colour: string }[]; tools: Tool[]; choices?: { plant?: string[] }; knobs: Knob[]; notes: Note[]; habitats?: Habitat[]; names?: Record<string, string[]>;
  work_max?: number; can_paint?: boolean; can_drift?: boolean; can_light?: boolean; can_blow?: boolean; can_deer?: boolean; plants?: boolean; gust_years?: Record<string, number> | null; drift?: Drift; usual_drift?: Drift; native?: Record<string, number> | null; painted?: number;
};
/** A place a deer thought of: MJ as it expected them, None where the place was dropped. */
export type Tried = { cell: number; why: string; food: number | null; cold: number | null; walk: number | null; luck: number | null; score: number | null; water: number | null };
export type Day = { start: number; first: number; second: number; how: string; mother: number; kg: number; fat_share: number; eaten: number; milk: number; upkeep: number; cold: number; walk: number; womb: number; suckling: number; lost: number; body: number; first_choice: Tried[]; second_choice: Tried[] };
/** One deer's month, or why it cannot be told. */
export type Told = { none?: string; ended?: { day: number; cause: string }; home?: [number, number]; born?: number; day?: number; days?: (Day | null)[] };
/** The deer at the end of a packet, and how many each season shows. */
export type Herd = { kills?: [number, number][][];  held?: number; fenced?: number[]; all: number; most: number; hinds: number; stags: number; calves: number; births: number; deaths: number; shots: number[][]; wolves?: number; packs?: number; killed?: number; grounds?: [number, number, number, number][] /* m east and south of the corner, grown, pups */ };
export type World = Head & { c: number; land: Uint8Array; elev: Uint16Array; rgb: number[][] };

export type Layer = {
  key: string; group: string; label: string; unit: string; status: string; text: string; digits?: number;
  ramp?: string; colours?: string[]; labels?: string[]; live?: string; lo: number; step: number; max?: number; none?: number; span?: number;
  months?: boolean; kinds?: string[]; agg?: string; data?: Uint16Array;
  memo?: Record<number, Float32Array>; spans?: Record<string, [number, number]>; means?: Record<number, number[]>;
};
export type Ground = { layers: Layer[]; elev: Float32Array };

export type Actor = { name: string; policy: string | null; free: boolean; work: number; place: [number, number] };
export type PacketHead = { why?: string; fate?: Record<string, number>; times: number[]; layers: string[]; ms?: number; mean: number[]; stats: string[]; actors: Actor[]; deer?: Herd; felt?: Record<keyof Felt, (number | null)[]> };
/** One year as drawn: a byte a cell for each picture. */
export type Felt = Partial<Record<"warm" | "summer" | "winter" | "rain" | "drink" | "deer" | "born" | "died" | "fat" | "wolves" | "killed", number>>;
export type Frame = { t: number; felt?: Felt; cover: Uint8Array; height: Uint8Array; taxon: Uint8Array; blown?: Uint8Array; burned?: Uint8Array; end?: End; deer?: Uint16Array[]; kills?: [number, number][] /* season, cell: deer that wolves killed that year */ };
/** The last year of a packet, which also says what every species has. */
export type End = { h: PacketHead; frame: Frame; total: Uint8Array; share: Uint8Array; i: number };

export type Cell = { x: number; y: number; mx: number; my: number };
export type Pick = Cell & { r: number };
export type Reply = { ok?: boolean; reason?: string; packet: number; year: number };

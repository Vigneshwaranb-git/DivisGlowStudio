/** The three drape styles of the pleating demo. `amount` drives the shader (0 = loose waves, 1 = sharp box pleats). */
export const PLEAT_MODES = [
  { id: "loose", amount: 0 },
  { id: "soft", amount: 0.55 },
  { id: "box", amount: 1 },
] as const;

export type PleatMode = (typeof PLEAT_MODES)[number]["id"];

export const pleatAmount = (id: PleatMode): number => PLEAT_MODES.find((m) => m.id === id)?.amount ?? 0;

/** Wording for the demo; Tamil comes from lib/copy-ta.json (draft, see docs/TAMIL_COPY_REVIEW.md). */
export type PleatCopy = {
  eyebrow: string;
  title: string;
  intro: string;
  group: string;
  labels: Record<PleatMode, string>;
  texts: Record<PleatMode, string>;
  cta: string;
  note: string;
};

export const PLEAT_COPY_EN: PleatCopy = {
  eyebrow: "Saree pleating",
  title: "See how pleating shapes a saree",
  intro: "Choose a style to watch the silk change.",
  group: "Drape style",
  labels: { loose: "Loose drape", soft: "Soft pleats", box: "Box pleats" },
  texts: {
    loose: "The silk falls freely in soft waves.",
    soft: "Even, gentle folds that hold their shape.",
    box: "Sharp, evenly spaced box folds with crisp edges.",
  },
  cta: "Book saree pleating",
  note: "An illustration of the idea, not a photo of our work.",
};

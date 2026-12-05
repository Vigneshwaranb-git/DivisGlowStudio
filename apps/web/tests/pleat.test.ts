import { describe, expect, it } from "vitest";
import copy from "@/lib/copy-ta.json";
import { PLEAT_MODES, pleatAmount } from "@/lib/pleat";
import { PLEAT_COPY_EN } from "@/components/pleat-demo";

describe("pleating demo", () => {
  it("maps each style to a shader amount from loose (0) to sharp box pleats (1), in order", () => {
    expect(PLEAT_MODES.map((m) => m.id)).toEqual(["loose", "soft", "box"]);
    expect(PLEAT_MODES.map((m) => pleatAmount(m.id))).toEqual([0, 0.55, 1]);
  });
  it("has English wording for every style and Tamil keys for all of it", () => {
    for (const m of PLEAT_MODES) {
      expect(PLEAT_COPY_EN.labels[m.id].length).toBeGreaterThan(2);
      expect(PLEAT_COPY_EN.texts[m.id].length).toBeGreaterThan(10);
      expect(`pleat.${m.id}` in copy && `pleat.${m.id}.text` in copy).toBe(true);
    }
    for (const k of ["eyebrow", "title", "intro", "group", "cta", "note"]) expect(`pleat.${k}` in copy).toBe(true);
  });
});

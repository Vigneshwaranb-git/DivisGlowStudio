import { describe, expect, it } from "vitest";
import copy from "@/lib/copy-ta.json";
import { PLEAT_COPY_EN, PLEAT_MODES } from "@/lib/pleat";

describe("pleating demo", () => {
  it("has the three styles in order", () => {
    expect(PLEAT_MODES.map((m) => m.id)).toEqual(["loose", "soft", "box"]);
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

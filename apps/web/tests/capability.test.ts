import { describe, expect, it } from "vitest";
import { MIN_3D_WIDTH, decide3d, type Env } from "@/lib/capability";

const strong: Env = { enabled: true, reducedMotion: false, saveData: false, deviceMemory: 8, hardwareConcurrency: 8, viewportWidth: 1440, coarsePointer: false, webgl: true };
const why = (over: Partial<Env>) => {
  const v = decide3d({ ...strong, ...over });
  return v.run ? "run" : v.reason;
};

describe("3D or still image", () => {
  it("runs on a capable desktop", () => {
    expect(decide3d(strong)).toEqual({ run: true });
  });
  it("falls back for each of the rules", () => {
    expect(why({ enabled: false })).toMatch(/NEXT_PUBLIC_ENABLE_3D/);
    expect(why({ reducedMotion: true })).toBe("prefers-reduced-motion");
    expect(why({ saveData: true })).toBe("Save-Data");
    expect(why({ deviceMemory: 4 })).toBe("low memory");
    expect(why({ deviceMemory: 2 })).toBe("low memory");
    expect(why({ hardwareConcurrency: 4 })).toBe("few CPU cores");
    expect(why({ webgl: false })).toBe("no WebGL");
  });
  it("never runs on phone-sized screens, whatever the hardware", () => {
    expect(why({ viewportWidth: MIN_3D_WIDTH - 1 })).toBe("narrow screen");
    expect(why({ viewportWidth: 390 })).toBe("narrow screen");
    expect(why({ viewportWidth: MIN_3D_WIDTH })).toBe("run");
  });
  it("skips touch tablets but allows large touch laptops", () => {
    expect(why({ coarsePointer: true, viewportWidth: 820 })).toBe("touch tablet");
    expect(why({ coarsePointer: true, viewportWidth: 1280 })).toBe("run");
  });
  it("treats unknown memory/cores (Safari, Firefox) as capable", () => {
    expect(why({ deviceMemory: undefined, hardwareConcurrency: undefined })).toBe("run");
  });
  it("checks the cheap rules before the WebGL probe result matters (reason order is stable)", () => {
    expect(why({ reducedMotion: true, webgl: false })).toBe("prefers-reduced-motion");
  });
});

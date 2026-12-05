import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  esbuild: { jsx: "automatic" },
  resolve: { alias: { "@": path.resolve(__dirname) } },
  test: { environment: "node", include: ["tests/**/*.test.ts"], testTimeout: 20_000, hookTimeout: 20_000 }, // generous: slow laptops and CI cold-start module imports
});

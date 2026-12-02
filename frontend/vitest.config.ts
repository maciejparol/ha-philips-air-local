import { defineConfig } from "vitest/config";

export default defineConfig({
  define: { __VERSION__: JSON.stringify("test") },
  test: {
    environment: "happy-dom",
    coverage: {
      provider: "v8",
      include: ["src/**"],
      reporter: ["text-summary", ["text", { file: "coverage.txt" }]],
      thresholds: { statements: 90, branches: 80, functions: 90, lines: 90 },
    },
  },
});

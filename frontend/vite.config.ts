import { defineConfig } from "vitest/config";
import vue from "@vitejs/plugin-vue";

export default defineConfig(({ mode }) => ({
  base: mode === "pages" ? "/mon-double/" : "/",
  plugins: [vue()],
  server: {
    proxy: {
      "/v1": "http://127.0.0.1:8792",
      "/health": "http://127.0.0.1:8792",
    },
  },
  test: { include: ["src/**/*.test.ts"] },
}));

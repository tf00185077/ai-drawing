import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const isolated = process.env.AI_DRAWING_ISOLATED_DEV === "1";
const backendTarget = isolated ? "http://127.0.0.1:18001" : "http://127.0.0.1:8001";

export default defineConfig({
  cacheDir: process.env.AI_DRAWING_VITE_CACHE || "node_modules/.vite",
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/setupTests.js"],
  },
  server: {
    ...(isolated && { port: 15173, strictPort: true, host: "127.0.0.1" }),
    proxy: {
      "/api": {
        target: backendTarget,
        changeOrigin: true,
        // Preserve the client address for the Backend's local publishing endpoints.
        xfwd: true,
      },
      // Leave /gallery and /gallery/ (including queries) to the SPA.
      "^/gallery/(?![?]|$)": {
        target: backendTarget,
        changeOrigin: true,
      },
    },
  },
});

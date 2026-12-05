import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "prompt",
      injectRegister: false,
      manifest: {
        name: "Scout — personal career agent",
        short_name: "Scout",
        description: "A private, evidence-backed career operator.",
        theme_color: "#13251f",
        background_color: "#f6f3ea",
        display: "standalone",
        start_url: "/",
        icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }],
      },
      workbox: { navigateFallback: "/index.html", cleanupOutdatedCaches: true },
    }),
  ],
  build: {
    outDir: "../src/scout/interfaces/api/static/dist",
    emptyOutDir: true,
  },
  server: { proxy: { "/api": "http://127.0.0.1:8765" } },
});

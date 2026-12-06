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
        id: "/",
        name: "Scout — private career operator",
        short_name: "Scout",
        description:
          "A private, local-first career operator: evidence-backed applications, interview prep, follow-ups and offers.",
        lang: "en",
        dir: "ltr",
        theme_color: "#13251f",
        background_color: "#f6f3ea",
        display: "standalone",
        orientation: "any",
        start_url: "/",
        scope: "/",
        categories: ["productivity", "business", "career"],
        icons: [
          { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
          { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
          {
            src: "/icon-maskable-512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
          { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
        ],
        shortcuts: [
          {
            name: "Today",
            short_name: "Today",
            url: "/#/",
            icons: [{ src: "/icon-192.png", sizes: "192x192" }],
          },
          {
            name: "Jobs",
            short_name: "Jobs",
            url: "/#/jobs",
            icons: [{ src: "/icon-192.png", sizes: "192x192" }],
          },
          {
            name: "Interviews",
            short_name: "Interviews",
            url: "/#/interviews",
            icons: [{ src: "/icon-192.png", sizes: "192x192" }],
          },
          {
            name: "Offers",
            short_name: "Offers",
            url: "/#/offers",
            icons: [{ src: "/icon-192.png", sizes: "192x192" }],
          },
        ],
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

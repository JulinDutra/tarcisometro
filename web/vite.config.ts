import { defineConfig } from "vite";

export default defineConfig({
  // no GitHub Pages o site mora em /<repositório>/; o workflow passa BASE_PATH
  base: process.env.BASE_PATH ?? "/",
  server: {
    port: 5173,
    // a API local roda em 8010 (8000 costuma estar ocupada); mude com API_URL
    proxy: { "/api": process.env.API_URL ?? "http://127.0.0.1:8010" },
  },
  build: { target: "es2020", outDir: "dist" },
});

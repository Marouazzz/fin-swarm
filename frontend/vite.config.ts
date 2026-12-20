import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En développement, les appels /api et /ws sont redirigés vers le backend FastAPI.
// Ils ne servent que si VITE_USE_MOCK=false (voir .env.example).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em dev, /api vai para o FastAPI (sem CORS). Em produção o FastAPI serve o build.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://localhost:8000" },
  },
});

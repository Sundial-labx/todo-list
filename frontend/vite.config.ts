import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the UI is served on :5173 and every /api request is proxied to the
// FastAPI server on :8000, so the browser never needs CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
});

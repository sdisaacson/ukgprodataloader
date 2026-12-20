import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev proxy: the SPA talks to the FastAPI backend same-origin, exactly like
// the production nginx container does.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/metrics": "http://127.0.0.1:8000",
      "/files-static": "http://127.0.0.1:8000",
    },
  },
});

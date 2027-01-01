import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "./",
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://localhost:8785",
      "/public": "http://localhost:8785",
      "/webhook": "http://localhost:8785",
      "/mcp": "http://localhost:8785",
    },
  },
});

import react from "@vitejs/plugin-react";
import path from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "src"),
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    port: parseInt(process.env.NATIVEMIND_FRONTEND_PORT || '5173', 10),
    strictPort: false,
    host: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${process.env.NATIVEMIND_BACKEND_PORT || '8000'}`,
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: parseInt(process.env.NATIVEMIND_FRONTEND_PORT || '5173', 10),
    strictPort: false,
    host: true,
  },
});

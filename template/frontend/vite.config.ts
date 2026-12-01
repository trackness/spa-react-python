import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The paths FastAPI serves; a feature adds its own path here (D0-06, D0-07).
// changeOrigin: false keeps the browser's Host, which FastAPI uses for redirects and URLs.
export function backendProxy(target: string) {
  return {
    "/api/": { target, changeOrigin: false },
    "/healthz": { target, changeOrigin: false },
  };
}

export default defineConfig(() => {
  // The backend's PORT, from the environment only: the backend alone loads backend/.env, into its own process (D0-08).
  const PORT = process.env.PORT || "8000";
  return {
    plugins: [
      tanstackRouter({ target: "react", autoCodeSplitting: true }),
      react(),
      tailwindcss(),
    ],
    resolve: { alias: { "@": path.resolve(import.meta.dirname, "./src") } },
    server: {
      port: Number(process.env.FRONTEND_PORT || 5173),
      strictPort: true,
      proxy: backendProxy(`http://127.0.0.1:${PORT}`),
    },
  };
});

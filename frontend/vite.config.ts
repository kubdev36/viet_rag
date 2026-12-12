import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // Khi phát triển: chuyển /api sang backend đang chạy ở cổng 8000.
    proxy: { "/api": "http://localhost:8000" },
  },
});

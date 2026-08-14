import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 开发环境将 /api 与 /ws 统一代理到 FastAPI 后端（:8000），
// 同时解决 HTTP 与 WebSocket 的跨域问题；生产环境建议 nginx 同源反代。
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/ws": {
        target: "ws://localhost:8000",
        ws: true,
      },
    },
  },
});

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const server = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 }, // the site's security policy refuses data: fonts
  server: { proxy: { "/api": server, "/audio": server }, fs: { allow: [".."] } },
});

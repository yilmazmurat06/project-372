import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Backend CORS yalnızca http://localhost:5173 adresine izin veriyor; port sabit kalmalı.
export default defineConfig({
  plugins: [react()],
  // /api isteğe bağlı vekil: VITE_API_URL=http://localhost:5173/api verilirse istekler aynı kökenden gider
  // (CORS gerekmez; örn. başka kökene isteği engelleyen gömülü tarayıcılar). Varsayılan kurulum etkilenmez.
  server: {
    host: "localhost",
    port: 5173,
    strictPort: true,
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } },
  },
});

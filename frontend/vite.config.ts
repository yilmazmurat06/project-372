import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Backend CORS yalnızca http://localhost:5173 adresine izin veriyor; port sabit kalmalı.
export default defineConfig({
  plugins: [react()],
  server: { host: "localhost", port: 5173, strictPort: true },
});

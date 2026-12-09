import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// GitHub Pages(サブパス配信)でも動くよう相対パスでビルドする
export default defineConfig({ base: "./", plugins: [react()] });

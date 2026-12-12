import { defineConfig } from "vite";
const upstream = "http://127.0.0.1:8766";
export default defineConfig({server:{host:"127.0.0.1",proxy:{"/api":upstream,"/research":upstream,"/media":upstream}}});

import { readFileSync } from "node:fs"
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const lang = 'assets/ocr-eng-v1/eng.traineddata.gz'
const data = () => readFileSync('node_modules/@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz')
export default defineConfig({
  plugins: [
    {
      name: "local-ocr-language",
      generateBundle() { this.emitFile({type:"asset",fileName:lang,source:data()}) },
      configureServer(server) {
        server.middlewares.use("/"+lang, (_req,res) => { res.end(data()) })
      }
    },
    react(),
    tailwindcss(),
  ],
  server: {
    port: 5174,
    host: '127.0.0.1',
    proxy: Object.fromEntries(
      ['/api', '/matches', '/generate', '/simulate', '/teams', '/odds'].map((route) => [
        route,
        {
          target: process.env.VITE_BACKEND_PORT
            ? `http://127.0.0.1:${process.env.VITE_BACKEND_PORT}`
            : 'http://127.0.0.1:8000',
          changeOrigin: true
        }
      ])
    )
  },
  build: {
    chunkSizeWarningLimit: 1200
  }
})

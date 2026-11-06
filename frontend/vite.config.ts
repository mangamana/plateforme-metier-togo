import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Le fichier .env unique se trouve à la racine du dépôt.
// Dans Docker, les variables VITE_* sont injectées directement par Compose.
const envDir = fileURLToPath(new URL('..', import.meta.url))
const usePolling = process.env.VITE_USE_POLLING === 'true'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  envDir,
  build: {
    // Budget suivi en gzip (objectif < 200 Ko pour le JS initial, docs/architecture.md § 10).
    // Le seuil de Vite porte sur la taille non compressée : relevé en conséquence.
    chunkSizeWarningLimit: 650,
  },
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    // Nécessaire pour détecter les modifications de fichiers montés depuis Windows.
    watch: usePolling ? { usePolling: true, interval: 300 } : undefined,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    restoreMocks: true,
    testTimeout: 15_000,
    // Limite la contention (jsdom est gourmand) : suite stable même avec Docker en parallèle.
    maxWorkers: 2,
  },
})

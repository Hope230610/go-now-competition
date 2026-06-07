import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: true,
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/test/**', 'src/**/*.d.ts', 'src/main.tsx'],
      thresholds: {
        'src/components/**': {
          statements: 80,
          branches: 80,
          functions: 80,
          lines: 80,
        },
        'src/pages/**': {
          statements: 80,
          branches: 80,
          functions: 80,
          lines: 80,
        },
        'src/store/**': {
          statements: 90,
          branches: 90,
          functions: 90,
          lines: 90,
        },
        'src/services/**': {
          statements: 90,
          branches: 90,
          functions: 90,
          lines: 90,
        },
      },
    },
  },
});

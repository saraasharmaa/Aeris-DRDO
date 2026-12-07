/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: { 950: '#080d18', 900: '#0b1220', 850: '#0f1829', 800: '#131f35', 700: '#1b2a45', 600: '#27395a' },
        slate2: { 300: '#a9b7d0', 400: '#8393b2', 500: '#64748f' },
        steel: { 300: '#9fb8e4', 400: '#7f9fd6', 500: '#6385c3', 600: '#4b6aa6' },
        ok: '#5fb49c', warn: '#d4a45a', bad: '#c96a6a',
      },
      fontFamily: { sans: ['Inter', 'system-ui', 'sans-serif'], mono: ['JetBrains Mono', 'ui-monospace', 'monospace'] },
    },
  },
  plugins: [],
}

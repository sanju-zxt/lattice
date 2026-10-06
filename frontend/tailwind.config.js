/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./app/**/*.{js,ts,jsx,tsx}', './components/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        lattice: {
          bg: '#070A12',
          panel: '#0B1020',
          panel2: '#0E1428',
          line: 'rgba(255,255,255,0.07)',
          lineStrong: 'rgba(255,255,255,0.12)',
          text: '#E7ECF5',
          muted: '#8B96AD',
          dim: '#5C6680',
          cyan: '#00D4FF',
          purple: '#7C3AED',
          ok: '#34D399',
          warn: '#FBBF24',
          crit: '#F87171',
        },
      },
      fontFamily: {
        sans: ['var(--font-sans)', 'system-ui', 'Segoe UI', 'sans-serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'monospace'],
      },
      boxShadow: {
        panel: '0 1px 0 0 rgba(255,255,255,0.03) inset, 0 8px 24px -12px rgba(0,0,0,0.6)',
        lift: '0 12px 32px -12px rgba(0,0,0,0.65)',
      },
    },
  },
  plugins: [],
};

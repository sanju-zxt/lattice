/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./app/**/*.{js,ts,jsx,tsx}', './components/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        lattice: {
          bg: '#080C18',
          panel: '#0A0F1E',
          cyan: '#00D4FF',
          purple: '#7C3AED',
          green: '#00FF88',
          red: '#FF4444',
        },
      },
    },
  },
  plugins: [],
}
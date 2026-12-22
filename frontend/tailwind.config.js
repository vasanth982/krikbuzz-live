import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    path.join(__dirname, 'index.html'),
    path.join(__dirname, 'src/**/*.{js,jsx,ts,tsx}'),
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#050a12',
          900: '#08101d',
          850: '#0c1627',
          800: '#101d33',
          700: '#182946',
          600: '#243a60',
        },
        lime: {
          electric: '#a3e635',
          glow: '#bef264',
        },
        pitch: {
          DEFAULT: '#22c55e',
          dark: '#16a34a',
        },
      },
      fontFamily: {
        display: ['Outfit', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        broadcast: '0 20px 50px -20px rgba(0, 0, 0, 0.75)',
        lime: '0 0 24px -6px rgba(163, 230, 53, 0.45)',
        wicket: '0 0 28px -4px rgba(239, 68, 68, 0.55)',
      },
      keyframes: {
        'pulse-live': {
          '0%, 100%': { opacity: '1', transform: 'scale(1)' },
          '50%': { opacity: '0.45', transform: 'scale(1.15)' },
        },
        'pop-in': {
          '0%': { opacity: '0', transform: 'translateY(8px) scale(0.95)' },
          '100%': { opacity: '1', transform: 'translateY(0) scale(1)' },
        },
        'slide-down': {
          '0%': { opacity: '0', transform: 'translateY(-16px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'wicket-flash': {
          '0%': { boxShadow: '0 0 0 0 rgba(239, 68, 68, 0.65)' },
          '70%': { boxShadow: '0 0 0 18px rgba(239, 68, 68, 0)' },
          '100%': { boxShadow: '0 0 0 0 rgba(239, 68, 68, 0)' },
        },
      },
      animation: {
        'pulse-live': 'pulse-live 1.6s ease-in-out infinite',
        'pop-in': 'pop-in 0.28s ease-out both',
        'slide-down': 'slide-down 0.3s ease-out both',
        'wicket-flash': 'wicket-flash 0.9s ease-out 2',
      },
    },
  },
  plugins: [],
}

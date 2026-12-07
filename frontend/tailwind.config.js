/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#176B52',
        deep: '#104B3C',
        mint: '#EAF5EF',
        cream: '#FAF8F2',
        canvas: '#F7F8F5',
        ink: '#24352F',
        muted: '#69776F',
        line: '#E4EAE5',
        success: '#23865B',
        warning: '#E9A23B',
        danger: '#C94C4C',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        telugu: ['"Noto Sans Telugu"', '"Plus Jakarta Sans"', 'sans-serif'],
        devanagari: ['"Noto Sans Devanagari"', '"Plus Jakarta Sans"', 'sans-serif'],
      },
      borderRadius: {
        xl2: '1.5rem',
      },
      boxShadow: {
        soft: '0 1px 2px rgba(16, 75, 60, 0.04), 0 12px 32px -12px rgba(16, 75, 60, 0.14)',
        lift: '0 18px 45px -20px rgba(16, 75, 60, 0.35)',
      },
      keyframes: {
        'pulse-ring': {
          '0%': { transform: 'scale(0.92)', opacity: '0.55' },
          '70%': { transform: 'scale(1.28)', opacity: '0' },
          '100%': { transform: 'scale(1.28)', opacity: '0' },
        },
        wave: {
          '0%, 100%': { transform: 'scaleY(0.35)' },
          '50%': { transform: 'scaleY(1)' },
        },
        rise: {
          from: { opacity: '0', transform: 'translateY(10px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '100%': { transform: 'translateX(100%)' },
        },
      },
      animation: {
        'pulse-ring': 'pulse-ring 2.4s cubic-bezier(0.24, 0.6, 0.35, 1) infinite',
        wave: 'wave 1.1s ease-in-out infinite',
        rise: 'rise 0.45s ease-out both',
        shimmer: 'shimmer 1.6s infinite',
      },
    },
  },
  plugins: [],
}

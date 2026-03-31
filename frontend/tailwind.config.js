/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        jamaica: {
          gold: '#FED100',
          'gold-light': '#FFF3B0',
          'gold-dark': '#D4AD00',
          green: '#009B3A',
          'green-light': '#E6F5EC',
          'green-dark': '#007A2E',
          black: '#1A1A1A',
        },
        cream: {
          50: '#FEFDFB',
          100: '#FAF8F5',
          200: '#F5F0E8',
          300: '#EBE3D6',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
}

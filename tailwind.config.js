/** Scans templates and the Python that emits HTML (template filters, HTMX fragments). */
module.exports = {
  darkMode: 'class',
  content: [
    './templates/**/*.{html,js,txt}',
    './core/**/*.py',
    './jobs/**/*.py',
    './payments/**/*.py',
  ],
  safelist: [
    // message toasts build colour classes from message.tags
    { pattern: /(bg|text)-(success|error|info|warning|green|red|blue|yellow)-(100|200|400|500|800)/ },
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
      },
      colors: {
        ink: { 950: '#05081a', 900: '#070b1a', 850: '#0b1124', 800: '#0f1730', 700: '#18213f' },
      },
      keyframes: {
        'fade-up': { '0%': { opacity: 0, transform: 'translateY(16px)' }, '100%': { opacity: 1, transform: 'none' } },
        marquee: { '0%': { transform: 'translateX(0)' }, '100%': { transform: 'translateX(-50%)' } },
        float: { '0%,100%': { transform: 'translateY(0)' }, '50%': { transform: 'translateY(-10px)' } },
        shimmer: { '0%': { backgroundPosition: '-200% 0' }, '100%': { backgroundPosition: '200% 0' } },
        'gradient-x': { '0%,100%': { backgroundPosition: '0% 50%' }, '50%': { backgroundPosition: '100% 50%' } },
      },
      animation: {
        'fade-up': 'fade-up .6s cubic-bezier(.2,.7,.2,1) both',
        'fade-in-up': 'fade-up .4s ease-out both',
        marquee: 'marquee 40s linear infinite',
        float: 'float 6s ease-in-out infinite',
        shimmer: 'shimmer 2.2s linear infinite',
        'gradient-x': 'gradient-x 8s ease infinite',
        gradient: 'gradient-x 8s ease infinite',
      },
    },
  },
  plugins: [],
};

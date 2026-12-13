/** Tailwind 3.4.17 — gerado OFFLINE por scripts/build_tailwind.py.
 *
 *  Nao ha build step no runtime nem no deploy: o CSS resultante e commitado
 *  em src/web/static/fc-tailwind.css e o CI faz `git diff --exit-code` pra
 *  impedir drift. Node so existe na maquina do dev e no runner do CI.
 *
 *  A versao esta fixada em 3.4.17 porque e exatamente a que o Play CDN
 *  servia ate 2026-08-11. Nao subir pra v4 (config CSS-first, quebra tudo).
 *
 *  As cores apontam pra var(--fc-*) de fc-tokens.css, que passa a ser a
 *  fonte unica — antes o hex vivia duplicado aqui e no CSS. Seguro porque
 *  nenhuma template usa opacity modifier (bg-fc-red/50), o unico caso em
 *  que var() sem <alpha-value> quebraria.
 */
module.exports = {
  content: ['./src/web/templates/**/*.html'],
  theme: {
    extend: {
      colors: {
        'fc-red': {
          DEFAULT: 'var(--fc-red)',
          medium: 'var(--fc-red-medium)',
          dark: 'var(--fc-red-dark)',
          soft: 'var(--fc-red-soft)',
        },
        'fc-gray': {
          50: 'var(--fc-gray-50)',
          100: 'var(--fc-gray-100)',
          200: 'var(--fc-gray-200)',
          300: 'var(--fc-gray-300)',
          500: 'var(--fc-gray-500)',
          700: 'var(--fc-gray-700)',
          800: 'var(--fc-gray-800)',
          900: 'var(--fc-gray-900)',
        },
        'fc-green': { DEFAULT: 'var(--fc-green)', soft: 'var(--fc-green-soft)', text: 'var(--fc-green-text)' },
        'fc-gold': { DEFAULT: 'var(--fc-gold)', soft: 'var(--fc-gold-soft)', text: 'var(--fc-gold-text)' },
      },
      fontFamily: {
        sans: ['Montserrat', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace'],
      },
      fontSize: {
        display: ['56px', { lineHeight: '1.0', letterSpacing: '-0.025em' }],
      },
      transitionTimingFunction: {
        'fc-out': 'cubic-bezier(0.2, 0.8, 0.2, 1)',
        'fc-spring': 'cubic-bezier(0.34, 1.56, 0.64, 1)',
      },
    },
  },
}

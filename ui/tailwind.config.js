export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: { extend: {
    fontFamily: { sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'], mono: ['"IBM Plex Mono"', 'ui-monospace', 'monospace'] },
    colors: { bg: '#0b0e13', panel: '#121821', line: '#222c3a', ink: '#d8e0ec', mute: '#8091a8',
      ok: '#4fb477', run: '#e0a23a', bad: '#e0605a', info: '#5b9bd5' },
  } },
};

// Design tokens: "drawing sheet, with restraint" (owner spec, 5 Dec). Light theme only.
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: { extend: {
    fontFamily: { sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'], mono: ['"IBM Plex Mono"', 'ui-monospace', 'monospace'] },
    fontSize: { xs: ['12px', '1.5'], sm: ['14px', '1.5'], base: ['14px', '1.5'] },
    borderRadius: { DEFAULT: '4px', sm: '4px', md: '4px', lg: '4px' },
    colors: {
      paper: '#F7F5F0', sheet: '#FFFFFF', ink: '#1F2328', 'ink-2': '#57606A', line: '#D8D4CC', grid: '#ECE8E0',
      act: '#E8590C', done: '#2F7D4F', 'sev-high': '#B42318', 'sev-med': '#B54708', 'sev-low': '#57606A', info: '#57606A', focus: '#0B57D0',
    },
  } },
};

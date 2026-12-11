// Deadglaze Studios — brand geometry shared by the site templates and asset renderers.
// The emblem and the wordmark are pure vector geometry, so they render identically
// everywhere (no web font needed).

// Wordmark "DEADGLAZE": cap height 40, stroke 7.5, chamfered "cut ice" corners.
const GLYPHS = {
  D: { w: 30, d: 'M0 0H20L30 10V30L20 40H0Z M7.5 7.5V32.5H17L22.5 27V13L17 7.5Z' },
  E: { w: 24, d: 'M0 0H24V7.5H7.5V16.25H20V23.75H7.5V32.5H24V40H0Z' },
  A: { w: 32, d: 'M0 40L11 0H21L32 40H24.2L22.3 33H9.7L7.8 40Z M11.6 26H20.4L16 9.8Z' },
  G: { w: 30, d: 'M10 0H30V7.5H13L7.5 13V27L13 32.5H22.5V25H16V17.5H30V30L20 40H10L0 30V10Z' },
  L: { w: 22, d: 'M0 0H7.5V32.5H22V40H0Z' },
  Z: { w: 26, d: 'M0 0H26V7.5L9.5 32.5H26V40H0V32.5L16.5 7.5H0Z' },
};
const TRACK = 6;

function shift(d, dx) {
  // Offset every absolute X coordinate in a path that only uses M/L/H/V/Z commands.
  return d.replace(/([MLHVZ])([^MLHVZ]*)/g, (_, cmd, args) => {
    const nums = args.trim().length ? args.trim().split(/[\s,]+/).map(Number) : [];
    if (cmd === 'H') return 'H' + nums.map((n) => +(n + dx).toFixed(2)).join(' ');
    if (cmd === 'V' || cmd === 'Z') return cmd + nums.join(' ');
    const out = [];
    for (let i = 0; i < nums.length; i += 2) out.push(+(nums[i] + dx).toFixed(2), nums[i + 1]);
    return cmd + out.join(' ');
  });
}

export function wordmarkPath(text = 'DEADGLAZE') {
  let x = 0;
  const parts = [];
  for (const ch of text) {
    const g = GLYPHS[ch];
    if (!g) throw new Error('No glyph for ' + ch);
    parts.push(shift(g.d, x));
    x += g.w + TRACK;
  }
  return { d: parts.join(' '), width: x - TRACK, height: 40 };
}

export function wordmarkSvg({ className = '', title = 'Deadglaze', fill = 'currentColor' } = {}) {
  const { d, width, height } = wordmarkPath();
  const cls = className ? ` class="${className}"` : '';
  return `<svg${cls} viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${title}" focusable="false"><path fill="${fill}" fill-rule="evenodd" d="${d}"/></svg>`;
}

// Emblem: a fractured ice skull-shard. 64x64 viewBox.
export const EMBLEM_INNER = `
  <defs>
    <linearGradient id="dgIce" x1="0.15" y1="0" x2="0.85" y2="1">
      <stop offset="0" stop-color="#f4fcff"/><stop offset="0.55" stop-color="#bfe9fb"/><stop offset="1" stop-color="#6fb9da"/>
    </linearGradient>
    <mask id="dgCut" maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
      <polygon fill="#fff" points="32,2 56,14 54,38 42,61 22,61 10,38 8,14"/>
      <polygon points="13,26 28.5,31 27.5,40.5 15.5,36.5"/>
      <polygon points="51,26 35.5,31 36.5,40.5 48.5,36.5"/>
      <polygon points="32,42 29,49.5 35,49.5"/>
      <polygon points="12,51 52,51 52,53 12,53"/>
      <rect x="23.4" y="52" width="1.7" height="5.6"/><rect x="28.4" y="52" width="1.7" height="6.4"/>
      <rect x="33.9" y="52" width="1.7" height="6.4"/><rect x="38.9" y="52" width="1.7" height="5.6"/>
      <polyline fill="none" stroke="#000" stroke-width="1.6" points="32,1 30.2,8.5 33.6,14.5 30.8,21.5"/>
    </mask>
  </defs>
  <g mask="url(#dgCut)">
    <polygon fill="url(#dgIce)" points="32,2 56,14 54,38 42,61 22,61 10,38 8,14"/>
    <polygon fill="#fff" fill-opacity="0.38" points="32,2 8,14 32,22"/>
    <polygon fill="#0b2a3a" fill-opacity="0.16" points="32,2 56,14 32,22"/>
    <polygon fill="#0b2a3a" fill-opacity="0.22" points="32,22 56,14 54,38 42,61 32,61"/>
    <polygon fill="#fff" fill-opacity="0.10" points="32,22 8,14 10,38 22,61 32,61"/>
  </g>`;

// Mask children default to black fill, which is what we want for the cut-outs.
export function emblemSvg({ className = '', size = 64, label = '' } = {}) {
  const cls = className ? ` class="${className}"` : '';
  const a11y = label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"';
  return `<svg${cls} viewBox="0 0 64 64" width="${size}" height="${size}" ${a11y} focusable="false">${EMBLEM_INNER}</svg>`;
}

// Standalone files -----------------------------------------------------------
export function emblemFile() {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Deadglaze Studios emblem"><title>Deadglaze Studios</title>${EMBLEM_INNER}\n</svg>\n`;
}

// Favicon: emblem on a dark tile so it reads on light and dark browser chrome.
export function faviconFile() {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><title>Deadglaze Studios</title><rect width="64" height="64" rx="14" fill="#070b10"/><g transform="translate(6.4 6.4) scale(0.8)">${EMBLEM_INNER}</g>\n</svg>\n`;
}

export function lockupFile() {
  const { d, width } = wordmarkPath();
  // Emblem 64 tall on the left, wordmark + STUDIOS label to the right.
  const wx = 84;
  const total = wx + width;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} 64" role="img" aria-label="Deadglaze Studios"><title>Deadglaze Studios</title>${EMBLEM_INNER}
  <path fill="#e8f0f4" fill-rule="evenodd" transform="translate(${wx} 4)" d="${d}"/>
  <g fill="#8fdcff" transform="translate(${wx} 52)">${studiosBars(width)}</g>
</svg>\n`;
}

// A thin rule under the wordmark used in the lockup (keeps the file font-free).
function studiosBars(width) {
  return `<rect x="0" y="0" width="${width}" height="2.2"/>`;
}

// Deadglaze Studios — brand geometry shared by the site templates and asset renderers.
// The wordmark is pure vector geometry, so it renders identically everywhere
// (no web font needed).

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

// Emblem: the open-mouthed skull. It is a 3D model (_src/skull.py, Blender) rendered to
// _src/source/skull.png; render-assets.mjs cuts every size of it from that file.
export const EMBLEM = {
  hero: '/assets/brand/skull-1120.webp',
  heroSet: '/assets/brand/skull-640.webp 640w, /assets/brand/skull-1120.webp 1120w',
  small: '/assets/brand/skull-small.webp', // trimmed to the outline, for the header and other small spots
};
// The small emblem at a given height; width follows the trimmed outline.
export function emblemImg(height, { className = '', attrs = '' } = {}) {
  const cls = className ? ` class="${className}"` : '';
  return `<img${cls} src="${EMBLEM.small}" width="${Math.round(height * EMBLEM_RATIO)}" height="${height}" alt=""${attrs}>`;
}
export const EMBLEM_RATIO = 0.57;

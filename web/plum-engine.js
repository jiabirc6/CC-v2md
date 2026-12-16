/**
 * Pure Canvas 2D Chinese ink-wash Red Plum Blossom & Moonlit River engine
 * (疏影暗香 · 红梅江月 — "梅" of 岁寒三友 The Three Friends of Winter).
 *
 * Inspired by Lin Bu's classic verse:
 *   「疏影横斜水清浅，暗香浮动月黄昏」
 *
 * Composition:
 *   - Sweeping misty ink mountains & calm shallow river water with reflection
 *   - Dark mode: quiet moon mirrored softly on the dark river surface
 *   - Multi-layered gnarled ink plum boughs (铁干虬枝) framing the scroll:
 *       * Upper-left primary old plum bough with angular shoots & rich cinnabar blossoms
 *       * Lower-left gnarled rising plum branch anchoring the left bank
 *       * Upper-right & lower-right delicate pale/mid-ink plum branches framing the Kunyu map
 *   - Five-petal cinnabar & rouge plum blossoms with ink stamens, side blossoms, and buds
 *   - Drifting plum petals tumbling on the mountain breeze (triggering tiny river ripples
 *     when they touch the water) + gentle pointer-breeze petal shedding
 */
const PALETTES = {
    light: {
        deep: [24, 24, 24],
        rich: [44, 44, 42],
        mid: [78, 80, 78],
        pale: [122, 124, 120],
        mist: [154, 154, 148],
        water: [112, 120, 122],
        plum: [178, 50, 40],
        plumMid: [198, 82, 68],
        plumSoft: [216, 124, 112],
        inkAlpha: 0.92,
        washAlpha: 1,
        moon: null,
    },
    dark: {
        deep: [226, 224, 218],
        rich: [186, 188, 182],
        mid: [134, 138, 134],
        pale: [88, 94, 92],
        mist: [62, 68, 68],
        water: [126, 138, 140],
        plum: [218, 96, 80],
        plumMid: [228, 128, 112],
        plumSoft: [236, 162, 148],
        inkAlpha: 0.84,
        washAlpha: 0.95,
        moon: [228, 232, 224],
    },
};
const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
const lerp = (a, b, t) => a + (b - a) * t;
const easeInOutSine = (t) => 0.5 - 0.5 * Math.cos(Math.PI * t);
function mixRgb(a, b, t) {
    return [
        Math.round(a[0] + (b[0] - a[0]) * t),
        Math.round(a[1] + (b[1] - a[1]) * t),
        Math.round(a[2] + (b[2] - a[2]) * t),
    ];
}
function rgba(c, a = 1) {
    return `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${+a.toFixed(3)})`;
}
function mulberry32(seed) {
    let s = seed | 0;
    return () => {
        s = (s + 0x6d2b79f5) | 0;
        let t = Math.imul(s ^ (s >>> 15), 1 | s);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}
function hash2(ix, iy, seed) {
    let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
    n = (n ^ (n >>> 13)) | 0;
    n = Math.imul(n, 1274126177);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}
function valueNoise2(x, y, seed) {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = x - ix;
    const fy = y - iy;
    const ux = fx * fx * (3 - 2 * fx);
    const uy = fy * fy * (3 - 2 * fy);
    return lerp(lerp(hash2(ix, iy, seed), hash2(ix + 1, iy, seed), ux), lerp(hash2(ix, iy + 1, seed), hash2(ix + 1, iy + 1, seed), ux), uy);
}
function fbm2(x, y, seed, octaves = 4) {
    let sum = 0;
    let amp = 0.5;
    let freq = 1;
    let norm = 0;
    for (let i = 0; i < octaves; i++) {
        sum += valueNoise2(x * freq, y * freq, seed + i * 31) * amp;
        norm += amp;
        amp *= 0.5;
        freq *= 2.04;
    }
    return sum / norm;
}
function ridgeNoise1(x, seed, octaves = 4) {
    let sum = 0;
    let amp = 0.55;
    let freq = 1;
    let norm = 0;
    for (let i = 0; i < octaves; i++) {
        const n = valueNoise2(x * freq, i * 2.9, seed + i * 23);
        const r = 1 - Math.abs(n * 2 - 1);
        sum += r * r * amp;
        norm += amp;
        amp *= 0.48;
        freq *= 2.12;
    }
    return sum / norm;
}
function blendPalette(a, b, t) {
    return {
        deep: mixRgb(a.deep, b.deep, t),
        rich: mixRgb(a.rich, b.rich, t),
        mid: mixRgb(a.mid, b.mid, t),
        pale: mixRgb(a.pale, b.pale, t),
        mist: mixRgb(a.mist, b.mist, t),
        water: mixRgb(a.water, b.water, t),
        plum: mixRgb(a.plum, b.plum, t),
        plumMid: mixRgb(a.plumMid, b.plumMid, t),
        plumSoft: mixRgb(a.plumSoft, b.plumSoft, t),
        inkAlpha: lerp(a.inkAlpha, b.inkAlpha, t),
        washAlpha: lerp(a.washAlpha, b.washAlpha, t),
        moon: t < 0.5 ? a.moon : b.moon,
    };
}
function buildCloudRibbon(width, height, tone, alphaScale, seed) {
    const mw = Math.max(96, Math.min(220, Math.round(width / 6)));
    const mh = Math.max(36, Math.min(90, Math.round(height / 5)));
    const c = document.createElement("canvas");
    c.width = mw;
    c.height = mh;
    const g = c.getContext("2d");
    if (!g)
        return c;
    const img = g.createImageData(mw, mh);
    const d = img.data;
    for (let y = 0; y < mh; y++) {
        const ny = y / (mh - 1);
        const vFade = Math.sin(ny * Math.PI) ** 2;
        for (let x = 0; x < mw; x++) {
            const theta = (x / mw) * Math.PI * 2;
            const nx = Math.cos(theta) * 1.4 + 2.8;
            const nz = Math.sin(theta) * 1.4 + 2.8;
            const n1 = fbm2(nx, ny * 2.4 + nz * 0.35, seed, 4);
            const n2 = fbm2(nx * 2.1 + 4.3, ny * 3.6 - nz * 0.3, seed + 61, 3);
            const dens = clamp((n1 * 0.65 + n2 * 0.35 - 0.33) * 2.1, 0, 1);
            const idx = (y * mw + x) * 4;
            d[idx] = tone[0];
            d[idx + 1] = tone[1];
            d[idx + 2] = tone[2];
            d[idx + 3] = Math.round(dens * vFade * alphaScale * 255);
        }
    }
    g.putImageData(img, 0, 0);
    return c;
}
export function mountLandscape(canvas, opts) {
    const maybeCtx = canvas.getContext("2d");
    if (!maybeCtx) {
        return { canvas, setTheme() { }, breeze() { }, measure() { }, sync() { }, destroy() { } };
    }
    const ctx = maybeCtx;
    const targetFps = opts.fps ?? 30;
    const frameInterval = targetFps > 0 ? 1000 / targetFps : 0;
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    let isDark = opts.theme === "dark";
    let currentPal = PALETTES[isDark ? "dark" : "light"];
    let themeTrans = null;
    let W = 0;
    let H = 0;
    let dpr = 1;
    let waterY = 0;
    let skiff = null;
    let ripples = [];
    let egrets = [];
    let petals = [];
    let blossomAnchors = [];
    let dimBoxes = [];
    let dimMaskCanvas = null;
    let backdropCache = {};
    let cloudCache = {};
    let simTime = 0;
    let nextEgret = 6;
    let nextAmbientRipple = 2.6;
    let nextPetal = 1.4;
    let lastPtrRipple = 0;
    let lastPtrPetal = 0;
    let destroyed = false;
    let visible = true;
    let rafId = 0;
    let lastFrameMs = 0;
    let lastDrawMs = 0;
    const baseSeed = 16020519;
    function readDpr() {
        const cap = typeof opts.maxDpr === "function" ? opts.maxDpr() : (opts.maxDpr ?? 2);
        return Math.min(cap, window.devicePixelRatio || 1);
    }
    function ensureClouds(key) {
        if (cloudCache[key])
            return cloudCache[key];
        const pal = PALETTES[key];
        const entry = {
            far: buildCloudRibbon(W, H * 0.44, pal.mist, key === "dark" ? 0.22 : 0.18, baseSeed + 109),
            near: buildCloudRibbon(W, H * 0.32, pal.pale, key === "dark" ? 0.15 : 0.13, baseSeed + 419),
        };
        cloudCache[key] = entry;
        return entry;
    }
    /**
     * Paint calligraphic gnarled plum branches, five-petal cinnabar/rouge blossoms
     * with ink stamens, half-open side flowers, and plump crimson buds.
     */
    function createPlumPainter(b, r, pal, anchorsOut) {
        const drawBranch = (pts, wStart, wEnd, alpha, tone = pal.rich, moss = false) => {
            b.save();
            b.lineCap = "round";
            b.lineJoin = "round";
            for (let i = 0; i < pts.length - 1; i++) {
                const t0 = i / (pts.length - 1);
                const t1 = (i + 1) / (pts.length - 1);
                const [ax, ay] = pts[i];
                const [bx, by] = pts[i + 1];
                const mx = (ax + bx) * 0.5 + (r() - 0.5) * 4;
                const my = (ay + by) * 0.5 + (r() - 0.5) * 4;
                const lw = lerp(wStart, wEnd, (t0 + t1) * 0.5);
                // Core gnarled ink bough
                b.strokeStyle = rgba(tone, alpha * pal.inkAlpha);
                b.lineWidth = lw;
                b.beginPath();
                b.moveTo(ax, ay);
                b.quadraticCurveTo(mx, my, bx, by);
                b.stroke();
                // Deeper dry-ink edge stroke along thicker old trunks (老干苍劲笔意)
                if (lw > 2.4) {
                    b.strokeStyle = rgba(pal.deep, alpha * 0.45 * pal.inkAlpha);
                    b.lineWidth = Math.max(0.8, lw * 0.32);
                    b.beginPath();
                    b.moveTo(ax, ay - lw * 0.22);
                    b.quadraticCurveTo(mx, my - lw * 0.18, bx, by - lw * 0.16);
                    b.stroke();
                }
                // Occasional tiny moss dots (老梅点苔)
                if (moss && lw > 2.2 && r() < 0.65) {
                    b.fillStyle = rgba(pal.deep, alpha * 0.62 * pal.inkAlpha);
                    b.beginPath();
                    b.ellipse(mx + (r() - 0.5) * 4, my - lw * 0.35, 1.9 + r() * 1.4, 1.1 + r() * 0.8, r() * 2, 0, Math.PI * 2);
                    b.fill();
                }
            }
            b.restore();
        };
        const drawBlossom = (cx, cy, radius, alpha, optsFlower = {}) => {
            if (optsFlower.record !== false)
                anchorsOut.push({ x: cx, y: cy });
            b.save();
            b.translate(cx, cy);
            b.rotate(r() * Math.PI * 2);
            const primary = optsFlower.pale ? pal.plumSoft : pal.plum;
            const secondary = optsFlower.pale ? pal.plumSoft : pal.plumMid;
            // Soft watercolor rouge halo bleeding gently into Xuan paper
            const aura = b.createRadialGradient(0, 0, radius * 0.1, 0, 0, radius * 1.75);
            aura.addColorStop(0, rgba(pal.plumSoft, alpha * 0.22 * pal.washAlpha));
            aura.addColorStop(1, rgba(pal.plumSoft, 0));
            b.fillStyle = aura;
            b.beginPath();
            b.arc(0, 0, radius * 1.75, 0, Math.PI * 2);
            b.fill();
            const sideView = !!optsFlower.side;
            const count = sideView ? 3 : 5;
            const stepA = sideView ? 0.98 : (Math.PI * 2) / 5;
            const startA = sideView ? -0.98 : 0;
            for (let i = 0; i < count; i++) {
                const a = startA + i * stepA + (r() - 0.5) * 0.14;
                const pr = radius * (0.56 + r() * 0.14);
                const px = Math.cos(a) * radius * 0.58;
                const py = Math.sin(a) * radius * 0.58;
                const tone = i % 2 === 0 ? primary : secondary;
                b.fillStyle = rgba(tone, alpha * (0.68 + r() * 0.22) * pal.inkAlpha);
                b.beginPath();
                b.ellipse(px, py, pr * 0.94, pr * 0.84, a, 0, Math.PI * 2);
                b.fill();
            }
            // Calyx dot & fine dark-ink stamens (焦墨点蕊)
            b.fillStyle = rgba(pal.deep, alpha * 0.58 * pal.inkAlpha);
            b.beginPath();
            b.arc(0, 0, Math.max(1.0, radius * 0.19), 0, Math.PI * 2);
            b.fill();
            const stamens = sideView ? 3 : 5;
            b.strokeStyle = rgba(pal.deep, alpha * 0.5 * pal.inkAlpha);
            b.lineWidth = 0.6;
            for (let i = 0; i < stamens; i++) {
                const sa = (sideView ? -0.65 : 0) + (i / stamens) * (sideView ? 1.3 : Math.PI * 2) + (r() - 0.5) * 0.32;
                const sl = radius * (0.64 + r() * 0.34);
                const sx = Math.cos(sa) * sl;
                const sy = Math.sin(sa) * sl;
                b.beginPath();
                b.moveTo(0, 0);
                b.lineTo(sx, sy);
                b.stroke();
                b.fillStyle = rgba(pal.deep, alpha * 0.72 * pal.inkAlpha);
                b.beginPath();
                b.arc(sx, sy, 0.72, 0, Math.PI * 2);
                b.fill();
            }
            b.restore();
        };
        const drawBud = (cx, cy, size, ang, alpha, pale = false) => {
            b.save();
            b.translate(cx, cy);
            b.rotate(ang);
            b.fillStyle = rgba(pale ? pal.plumMid : pal.plum, alpha * 0.86 * pal.inkAlpha);
            b.beginPath();
            b.ellipse(size * 0.45, 0, size, size * 0.74, 0, 0, Math.PI * 2);
            b.fill();
            b.fillStyle = rgba(pal.deep, alpha * 0.68 * pal.inkAlpha);
            b.beginPath();
            b.arc(-size * 0.35, 0, size * 0.44, 0, Math.PI * 2);
            b.fill();
            b.restore();
        };
        return { drawBranch, drawBlossom, drawBud };
    }
    /** Paint all four corner/flank plum boughs framing the scroll (疏影横斜，四隅暗香). */
    function drawPlumGroves(b, r, pal, anchorsOut) {
        const narrow = W < 640;
        const s = narrow ? 0.72 : clamp(W / 1440, 0.84, 1.15);
        const { drawBranch, drawBlossom, drawBud } = createPlumPainter(b, r, pal, anchorsOut);
        // ─── 1. Upper-Left Hero Old Plum Bough (左上老梅虬枝 — 疏影探卷) ───
        const ulx = -14;
        const uly = H * (narrow ? 0.035 : 0.045);
        drawBranch([
            [ulx, uly],
            [ulx + 44 * s, uly + 26 * s],
            [ulx + 96 * s, uly + 15 * s],
            [ulx + 156 * s, uly + 36 * s],
            [ulx + 216 * s, uly + 17 * s],
            [ulx + 268 * s, uly + 28 * s],
        ], 6.8 * s, 1.1 * s, 0.78, pal.rich, true);
        // Crisp upward-pointing plum arrow shoot (梅梢如箭)
        drawBranch([
            [ulx + 90 * s, uly + 16 * s],
            [ulx + 130 * s, uly - 4 * s],
            [ulx + 186 * s, uly - 15 * s],
        ], 2.6 * s, 0.8 * s, 0.66);
        // Graceful downward-sweeping left-edge bough framing the left margin
        drawBranch([
            [ulx + 38 * s, uly + 24 * s],
            [ulx + 60 * s, uly + 64 * s],
            [ulx + 40 * s, uly + 114 * s],
            [ulx + 58 * s, uly + 162 * s],
        ], 3.5 * s, 0.9 * s, 0.72, pal.rich, true);
        // Delicate inner side twig from the downward bough
        drawBranch([
            [ulx + 52 * s, uly + 76 * s],
            [ulx + 88 * s, uly + 98 * s],
        ], 1.7 * s, 0.7 * s, 0.54);
        // Counter-shoot near upper-left tip
        drawBranch([
            [ulx + 150 * s, uly + 35 * s],
            [ulx + 186 * s, uly + 62 * s],
        ], 1.8 * s, 0.7 * s, 0.56);
        // Blossoms & buds along Upper-Left bough
        drawBlossom(ulx + 70 * s, uly + 19 * s, 9.2 * s, 0.9);
        drawBlossom(ulx + 55 * s, uly + 52 * s, 8.2 * s, 0.86);
        drawBlossom(ulx + 43 * s, uly + 96 * s, 7.6 * s, 0.82, { side: true });
        drawBlossom(ulx + 52 * s, uly + 140 * s, 6.8 * s, 0.78);
        drawBlossom(ulx + 134 * s, uly + 26 * s, 8.6 * s, 0.86);
        drawBlossom(ulx + 178 * s, uly + 32 * s, 7.4 * s, 0.8, { side: true });
        drawBlossom(ulx + 214 * s, uly + 19 * s, 7.8 * s, 0.8);
        drawBlossom(ulx + 136 * s, uly - 4 * s, 6.8 * s, 0.76, { side: true, pale: true });
        drawBlossom(ulx + 80 * s, uly + 94 * s, 6.2 * s, 0.72, { pale: true });
        drawBlossom(ulx + 176 * s, uly + 56 * s, 6.4 * s, 0.76);
        drawBud(ulx + 270 * s, uly + 28 * s, 3.2 * s, 0.2, 0.86);
        drawBud(ulx + 244 * s, uly + 22 * s, 2.8 * s, -0.3, 0.8);
        drawBud(ulx + 188 * s, uly - 15 * s, 2.9 * s, -0.25, 0.82);
        drawBud(ulx + 188 * s, uly + 64 * s, 2.9 * s, 0.65, 0.8);
        drawBud(ulx + 60 * s, uly + 164 * s, 3.0 * s, 1.35, 0.84);
        drawBud(ulx + 32 * s, uly + 124 * s, 2.6 * s, 2.2, 0.76);
        drawBud(ulx + 100 * s, uly + 10 * s, 2.7 * s, -0.5, 0.78);
        if (narrow)
            return;
        // ─── 2. Lower-Left Rising Old Plum Trunk (左下岸畔老梅 — 疏影映水) ───
        const llx = -12;
        const lly = H * 0.99;
        drawBranch([
            [llx, lly],
            [llx + 28 * s, lly - 48 * s],
            [llx + 58 * s, lly - 92 * s],
            [llx + 40 * s, lly - 146 * s],
            [llx + 68 * s, lly - 196 * s],
        ], 6.8 * s, 1.15 * s, 0.7, pal.rich, true);
        // Spreading waterside sub-branch reaching gracefully toward the river
        drawBranch([
            [llx + 52 * s, lly - 84 * s],
            [llx + 108 * s, lly - 72 * s],
            [llx + 172 * s, lly - 88 * s],
        ], 3.0 * s, 0.85 * s, 0.6);
        drawBranch([
            [llx + 44 * s, lly - 132 * s],
            [llx + 84 * s, lly - 148 * s],
        ], 1.8 * s, 0.7 * s, 0.52);
        drawBlossom(llx + 52 * s, lly - 112 * s, 8.2 * s, 0.85);
        drawBlossom(llx + 62 * s, lly - 168 * s, 7.4 * s, 0.8, { side: true });
        drawBlossom(llx + 96 * s, lly - 76 * s, 7.8 * s, 0.82);
        drawBlossom(llx + 142 * s, lly - 82 * s, 6.8 * s, 0.76, { pale: true });
        drawBlossom(llx + 34 * s, lly - 62 * s, 6.8 * s, 0.78, { side: true });
        drawBlossom(llx + 76 * s, lly - 144 * s, 6.2 * s, 0.74, { pale: true });
        drawBud(llx + 174 * s, lly - 89 * s, 3.0 * s, -0.25, 0.84);
        drawBud(llx + 69 * s, lly - 198 * s, 2.9 * s, -1.1, 0.82);
        drawBud(llx + 86 * s, lly - 149 * s, 2.6 * s, -0.35, 0.76);
        // ─── 3. Right-Edge Framing Plum Boughs (右侧斜梅伴舆图 — 浓淡衬景) ───
        // Lower-right rising gnarled plum bough framing the right shoreline
        const lrx = W + 12;
        const lry = H * 0.97;
        drawBranch([
            [lrx, lry],
            [lrx - 36 * s, lry - 56 * s],
            [lrx - 62 * s, lry - 114 * s],
            [lrx - 38 * s, lry - 178 * s],
            [lrx - 68 * s, lry - 236 * s],
        ], 6.6 * s, 1.1 * s, 0.72, pal.rich, true);
        drawBranch([
            [lrx - 52 * s, lry - 104 * s],
            [lrx - 108 * s, lry - 88 * s],
            [lrx - 162 * s, lry - 104 * s],
        ], 2.8 * s, 0.8 * s, 0.58);
        drawBranch([
            [lrx - 42 * s, lry - 166 * s],
            [lrx - 94 * s, lry - 182 * s],
        ], 1.9 * s, 0.7 * s, 0.52);
        drawBlossom(lrx - 52 * s, lry - 134 * s, 8.8 * s, 0.86);
        drawBlossom(lrx - 48 * s, lry - 194 * s, 7.6 * s, 0.82);
        drawBlossom(lrx - 94 * s, lry - 94 * s, 7.8 * s, 0.82, { side: true });
        drawBlossom(lrx - 138 * s, lry - 98 * s, 6.8 * s, 0.74, { pale: true });
        drawBlossom(lrx - 82 * s, lry - 178 * s, 6.6 * s, 0.74, { pale: true });
        drawBlossom(lrx - 30 * s, lry - 72 * s, 7.2 * s, 0.8, { side: true });
        drawBud(lrx - 70 * s, lry - 238 * s, 3.0 * s, -2.1, 0.84);
        drawBud(lrx - 164 * s, lry - 105 * s, 2.9 * s, -2.85, 0.82);
        drawBud(lrx - 96 * s, lry - 183 * s, 2.6 * s, -2.9, 0.76);
        // Upper-right delicate pale-ink overhanging plum twig (远梅一梢)
        const urx = W + 12;
        const ury = H * 0.075;
        drawBranch([
            [urx, ury],
            [urx - 54 * s, ury + 28 * s],
            [urx - 122 * s, ury + 20 * s],
            [urx - 178 * s, ury + 42 * s],
        ], 3.8 * s, 0.85 * s, 0.48, pal.mid, false);
        drawBranch([
            [urx - 68 * s, ury + 26 * s],
            [urx - 106 * s, ury + 58 * s],
        ], 1.7 * s, 0.65 * s, 0.4, pal.mid);
        drawBlossom(urx - 72 * s, ury + 26 * s, 7.4 * s, 0.72, { pale: true });
        drawBlossom(urx - 130 * s, ury + 24 * s, 6.8 * s, 0.68, { side: true, pale: true });
        drawBlossom(urx - 100 * s, ury + 54 * s, 6.2 * s, 0.62, { pale: true });
        drawBud(urx - 180 * s, ury + 43 * s, 2.8 * s, 2.8, 0.72, true);
        drawBud(urx - 154 * s, ury + 34 * s, 2.5 * s, 2.7, 0.66, true);
        // ─── 4. Center-Top Moon-Crossing Pale Plum Bough (疏影横斜 · 拂月暗香) ───
        // Sweeps gently into the open sky between the left ledger and the InkMap,
        // grazing the pale moon in dark mode like a classic Song-dynasty scroll.
        const cmx = W * 0.41;
        const cmy = -12;
        drawBranch([
            [cmx, cmy],
            [cmx + 18 * s, cmy + 36 * s],
            [cmx + 54 * s, cmy + 68 * s],
            [cmx + 108 * s, cmy + 92 * s],
            [cmx + 158 * s, cmy + 124 * s],
        ], 3.4 * s, 0.75 * s, 0.36, pal.mid, false);
        drawBranch([
            [cmx + 52 * s, cmy + 66 * s],
            [cmx + 16 * s, cmy + 104 * s],
            [cmx - 18 * s, cmy + 128 * s],
        ], 1.9 * s, 0.65 * s, 0.3, pal.mid, false);
        drawBranch([
            [cmx + 104 * s, cmy + 90 * s],
            [cmx + 144 * s, cmy + 74 * s],
        ], 1.4 * s, 0.6 * s, 0.28, pal.mid, false);
        drawBlossom(cmx + 46 * s, cmy + 62 * s, 7.2 * s, 0.56, { pale: true });
        drawBlossom(cmx + 92 * s, cmy + 86 * s, 6.8 * s, 0.54, { side: true, pale: true });
        drawBlossom(cmx + 136 * s, cmy + 110 * s, 6.2 * s, 0.5, { pale: true });
        drawBlossom(cmx + 14 * s, cmy + 104 * s, 6.4 * s, 0.52, { side: true, pale: true });
        drawBlossom(cmx + 132 * s, cmy + 78 * s, 5.4 * s, 0.46, { pale: true });
        drawBud(cmx + 160 * s, cmy + 125 * s, 2.5 * s, 0.55, 0.58, true);
        drawBud(cmx - 20 * s, cmy + 129 * s, 2.4 * s, 2.5, 0.54, true);
        drawBud(cmx + 146 * s, cmy + 73 * s, 2.2 * s, -0.35, 0.52, true);
    }
    /** Build the static misty mountains, river, moon & multi-branch red plum backdrop. */
    function buildBackdrop(key) {
        const pal = PALETTES[key];
        const c = document.createElement("canvas");
        c.width = Math.max(1, canvas.width);
        c.height = Math.max(1, canvas.height);
        const b = c.getContext("2d");
        if (!b)
            return c;
        b.scale(dpr, dpr);
        const r = mulberry32(baseSeed + 29);
        const narrow = W < 640;
        // 1. Atmospheric ink wash
        const washW = Math.max(80, Math.min(180, Math.round(W / 8)));
        const washH = Math.max(48, Math.min(110, Math.round(H / 6)));
        const wc = document.createElement("canvas");
        wc.width = washW;
        wc.height = washH;
        const wctx = wc.getContext("2d");
        if (wctx) {
            const img = wctx.createImageData(washW, washH);
            const d = img.data;
            for (let py = 0; py < washH; py++) {
                const ny = py / (washH - 1);
                for (let px = 0; px < washW; px++) {
                    const nx = px / (washW - 1);
                    const n = fbm2(nx * 3.1 + 2.4, ny * 2.2 + 1.1, baseSeed + 41, 4);
                    const skyVeil = Math.exp(-((ny / 0.36) ** 2)) * 0.42;
                    const waterBand = Math.exp(-(((ny - 0.82) / 0.22) ** 2)) * 0.68;
                    const amt = clamp((n - 0.26) * 1.7, 0, 1) * clamp(skyVeil + waterBand, 0, 1.1);
                    const tone = ny > 0.65 ? pal.water : pal.mist;
                    const idx = (py * washW + px) * 4;
                    d[idx] = tone[0];
                    d[idx + 1] = tone[1];
                    d[idx + 2] = tone[2];
                    d[idx + 3] = Math.round(amt * (key === "dark" ? 40 : 42) * pal.washAlpha);
                }
            }
            wctx.putImageData(img, 0, 0);
            b.drawImage(wc, 0, 0, W, H);
        }
        // 2. Dark mode: delicate tilted crescent moon & broken water reflection (梅梢钩月 · 暗香浮动)
        if (pal.moon) {
            const mx = W * (narrow ? 0.76 : 0.45);
            const my = H * 0.2;
            const mr = clamp(Math.min(W, H) * 0.072, 22, 34);
            // Soft nocturnal moonlight halo
            const halo = b.createRadialGradient(mx, my, mr * 0.35, mx, my, mr * 6.0);
            halo.addColorStop(0, rgba(pal.moon, 0.14));
            halo.addColorStop(0.32, rgba(pal.moon, 0.05));
            halo.addColorStop(1, rgba(pal.moon, 0));
            b.fillStyle = halo;
            b.fillRect(0, 0, W, H);
            // Painterly crescent moon rendered on an offscreen patch so shadow carving
            // never punches through the sky wash behind it.
            const pad = Math.ceil(mr * 1.6);
            const mc = document.createElement("canvas");
            mc.width = pad * 2;
            mc.height = pad * 2;
            const mg = mc.getContext("2d");
            if (mg) {
                mg.translate(pad, pad);
                mg.rotate(-0.42); // Classic graceful tilted Song-painting crescent
                // Lit lunar disc
                const disc = mg.createRadialGradient(-mr * 0.15, 0, mr * 0.1, 0, 0, mr);
                disc.addColorStop(0, rgba(pal.moon, 0.56));
                disc.addColorStop(0.82, rgba(pal.moon, 0.44));
                disc.addColorStop(1, rgba(pal.moon, 0));
                mg.fillStyle = disc;
                mg.beginPath();
                mg.arc(0, 0, mr, 0, Math.PI * 2);
                mg.fill();
                // Carve the lunar shadow cleanly to 100% transparency so no ghost circle remains
                mg.globalCompositeOperation = "destination-out";
                mg.fillStyle = "#000";
                mg.beginPath();
                mg.arc(mr * 0.44, -mr * 0.06, mr * 0.95, 0, Math.PI * 2);
                mg.fill();
                b.drawImage(mc, mx - pad, my - pad);
            }
            // Slender silver-moon shimmer on the dark river
            for (let i = 0; i < 7; i++) {
                const ry = waterY + 6 + i * 7.5;
                if (ry > H - 14)
                    break;
                const rw = mr * (0.95 - i * 0.09);
                b.fillStyle = rgba(pal.moon, Math.max(0.02, 0.11 - i * 0.014));
                b.beginPath();
                b.ellipse(mx + (r() - 0.5) * 9, ry, rw, 1.35, 0, 0, Math.PI * 2);
                b.fill();
            }
        }
        // 3. Soft misty ink mountain ranges
        const drawRange = (cfg) => {
            b.save();
            const step = Math.max(5, Math.round(W / 180));
            const pts = [];
            let minY = H;
            for (let x = 0; x <= W + step; x += step) {
                const nx = x / Math.max(W, 1);
                const mapClear = narrow ? 1 : (1 - 0.34 * Math.exp(-(((nx - 0.74) / 0.26) ** 2)));
                const rv = ridgeNoise1(nx * cfg.freq + cfg.seedOffset * 0.11, baseSeed + cfg.seedOffset, 4);
                const swell = 0.6 + 0.4 * Math.sin(nx * Math.PI * 1.8 + cfg.seedOffset * 0.7);
                const y = cfg.baseY - rv * swell * mapClear * cfg.amp;
                if (y < minY)
                    minY = y;
                pts.push([x, y]);
            }
            b.beginPath();
            b.moveTo(0, cfg.baseY + cfg.fadeDepth);
            for (const [x, y] of pts)
                b.lineTo(x, y);
            b.lineTo(W, cfg.baseY + cfg.fadeDepth);
            b.closePath();
            const grad = b.createLinearGradient(0, minY, 0, Math.min(H, cfg.baseY + cfg.fadeDepth));
            grad.addColorStop(0, rgba(cfg.body, cfg.alpha * pal.washAlpha));
            grad.addColorStop(0.36, rgba(cfg.body, cfg.alpha * 0.55 * pal.washAlpha));
            grad.addColorStop(0.75, rgba(cfg.body, cfg.alpha * 0.15 * pal.washAlpha));
            grad.addColorStop(1, rgba(cfg.body, 0));
            b.fillStyle = grad;
            b.fill();
            if (cfg.cunfa > 0) {
                b.save();
                b.clip();
                for (let i = 0; i < cfg.cunfa; i++) {
                    const pi = Math.floor(r() * (pts.length - 2)) + 1;
                    const [px, py] = pts[pi];
                    const dir = pts[pi + 1][1] >= pts[pi - 1][1] ? 1 : -1;
                    const len = cfg.amp * (0.26 + r() * 0.4);
                    const ang = Math.PI * 0.5 + dir * (0.25 + r() * 0.4);
                    b.strokeStyle = rgba(cfg.crest, cfg.alpha * (0.2 + r() * 0.2) * pal.washAlpha);
                    b.lineWidth = 0.9 + r() * 1.5;
                    b.lineCap = "round";
                    b.beginPath();
                    b.moveTo(px, py + r() * 5);
                    b.quadraticCurveTo(px + Math.cos(ang) * len * 0.5 + dir * 4, py + Math.sin(ang) * len * 0.5, px + Math.cos(ang) * len, py + Math.sin(ang) * len);
                    b.stroke();
                }
                b.restore();
            }
            b.beginPath();
            for (let i = 0; i < pts.length; i++) {
                const [x, y] = pts[i];
                if (i === 0)
                    b.moveTo(x, y);
                else
                    b.lineTo(x, y);
            }
            b.strokeStyle = rgba(cfg.crest, cfg.alpha * 0.58 * pal.washAlpha);
            b.lineWidth = 1.2;
            b.stroke();
            if (cfg.reflect) {
                b.beginPath();
                b.moveTo(0, waterY);
                for (const [x, y] of pts) {
                    const ry = waterY + (waterY - y) * 0.34;
                    b.lineTo(x, Math.min(H, ry));
                }
                b.lineTo(W, waterY);
                b.closePath();
                const rg = b.createLinearGradient(0, waterY, 0, Math.min(H, waterY + cfg.amp * 0.42));
                rg.addColorStop(0, rgba(cfg.body, cfg.alpha * 0.32 * pal.washAlpha));
                rg.addColorStop(1, rgba(cfg.body, 0));
                b.fillStyle = rg;
                b.fill();
            }
            b.restore();
        };
        drawRange({
            baseY: waterY - H * 0.16,
            amp: H * 0.26,
            freq: 2.5,
            seedOffset: 71,
            alpha: 0.1,
            body: pal.mist,
            crest: pal.pale,
            fadeDepth: H * 0.22,
            cunfa: 12,
        });
        drawRange({
            baseY: waterY - H * 0.07,
            amp: H * 0.21,
            freq: 3.3,
            seedOffset: 193,
            alpha: 0.14,
            body: pal.pale,
            crest: pal.mid,
            fadeDepth: H * 0.14,
            cunfa: 18,
        });
        drawRange({
            baseY: waterY,
            amp: H * 0.125,
            freq: 4.1,
            seedOffset: 347,
            alpha: 0.18,
            body: pal.mid,
            crest: pal.rich,
            fadeDepth: H * 0.04,
            cunfa: 16,
            reflect: true,
        });
        // 4. Shallow river surface wash (水清浅)
        const riverGrad = b.createLinearGradient(0, waterY, 0, H);
        riverGrad.addColorStop(0, rgba(pal.water, 0.11 * pal.washAlpha));
        riverGrad.addColorStop(0.55, rgba(pal.water, 0.045 * pal.washAlpha));
        riverGrad.addColorStop(1, rgba(pal.water, 0));
        b.fillStyle = riverGrad;
        b.fillRect(0, waterY, W, H - waterY);
        b.strokeStyle = rgba(pal.mid, 0.14 * pal.washAlpha);
        b.lineWidth = 0.8;
        for (let i = 0; i < 12; i++) {
            const lx = r() * W;
            const ly = waterY + 4 + r() * Math.max(8, H - waterY - 22);
            const lw = 28 + r() * 72;
            b.beginPath();
            b.moveTo(lx, ly);
            b.lineTo(lx + lw, ly);
            b.stroke();
        }
        // 5. Four-flank red plum groves (疏影红梅主景)
        const anchors = [];
        drawPlumGroves(b, r, pal, anchors);
        if (anchors.length > 0)
            blossomAnchors = anchors;
        return c;
    }
    function spawnPlumPetal(initial = false, at) {
        if (petals.length >= 16)
            return;
        let x;
        let y;
        if (at) {
            x = at.x + (Math.random() - 0.5) * 14;
            y = at.y + (Math.random() - 0.5) * 14;
        }
        else if (initial) {
            x = W * (0.04 + Math.random() * 0.92);
            y = H * (0.06 + Math.random() * 0.64);
        }
        else if (blossomAnchors.length > 0) {
            const a = blossomAnchors[Math.floor(Math.random() * blossomAnchors.length)];
            x = a.x + (Math.random() - 0.5) * 16;
            y = a.y + (Math.random() - 0.5) * 12;
        }
        else {
            x = 40 + Math.random() * 140;
            y = 20 + Math.random() * 60;
        }
        const driftRight = x < W * 0.55 ? 1 : -1;
        const toneIdx = (Math.random() < 0.45 ? 0 : Math.random() < 0.7 ? 1 : 2);
        petals.push({
            x,
            y,
            vx: at?.vx ?? driftRight * (9 + Math.random() * 14),
            vy: 12 + Math.random() * 13,
            rot: Math.random() * Math.PI * 2,
            rotVel: (Math.random() - 0.5) * 2.4,
            flip: Math.random() * Math.PI * 2,
            flipVel: 1.8 + Math.random() * 2.4,
            size: 3.4 + Math.random() * 2.4,
            age: 0,
            life: 6.5 + Math.random() * 4.5,
            phase: Math.random() * Math.PI * 2,
            alpha: 0.65 + Math.random() * 0.25,
            toneIdx,
        });
    }
    function spawnEgrets(initial = false) {
        if (W < 420 || egrets.length >= 3)
            return;
        const fromLeft = Math.random() < 0.55;
        const baseX = initial ? W * (0.38 + Math.random() * 0.14) : (fromLeft ? -30 : W + 30);
        const baseY = H * (0.18 + Math.random() * 0.2);
        const dir = fromLeft ? 1 : -1;
        const count = 2;
        for (let i = 0; i < count; i++) {
            egrets.push({
                x: baseX - dir * i * (20 + Math.random() * 10),
                y: baseY + (i - 0.5) * (9 + Math.random() * 5),
                vx: dir * (12 + Math.random() * 5),
                vy: (Math.random() - 0.5) * 1.5,
                size: 4.5 + Math.random() * 2,
                wingPhase: Math.random() * Math.PI * 2,
                wingSpeed: 3.8 + Math.random() * 1.1,
                alpha: 0.26 + Math.random() * 0.12,
            });
        }
    }
    function addRipple(x, y, maxR = 42, alpha = 0.2) {
        if (ripples.length >= 16)
            return;
        ripples.push({ x, y, age: 0, life: 2.1 + Math.random() * 1.1, maxR, alpha });
    }
    function buildScene() {
        waterY = H * 0.79;
        const narrow = W < 640;
        egrets = [];
        petals = [];
        skiff = W >= 380
            ? {
                x: W * (narrow ? 0.48 : 0.34),
                y: waterY + clamp((H - waterY) * 0.36, 12, 26),
                vx: 4.8,
                bobPhase: 0.7,
                oarPhase: 0,
                scale: narrow ? 0.78 : clamp(W / 1440, 0.86, 1.1),
                wakeTimer: 0.9,
            }
            : null;
        spawnEgrets(true);
        const initialPetals = narrow ? 6 : 14;
        for (let i = 0; i < initialPetals; i++)
            spawnPlumPetal(true);
    }
    function rebuildDimMask() {
        if (!W || !H || dimBoxes.length === 0) {
            dimMaskCanvas = null;
            return;
        }
        const c = dimMaskCanvas ?? (dimMaskCanvas = document.createElement("canvas"));
        const mw = Math.max(1, Math.ceil(W * 0.5));
        const mh = Math.max(1, Math.ceil(H * 0.5));
        if (c.width !== mw || c.height !== mh) {
            c.width = mw;
            c.height = mh;
        }
        const m = c.getContext("2d");
        if (!m)
            return;
        m.clearRect(0, 0, mw, mh);
        m.scale(0.5, 0.5);
        for (const box of dimBoxes) {
            const pad = 26;
            const cx = (box.left + box.right) * 0.5;
            const cy = (box.top + box.bottom) * 0.5;
            const rx = (box.right - box.left) * 0.5 + pad;
            const ry = (box.bottom - box.top) * 0.5 + pad;
            if (rx < 4 || ry < 4)
                continue;
            m.save();
            m.translate(cx, cy);
            m.scale(1, ry / rx);
            const g = m.createRadialGradient(0, 0, rx * 0.36, 0, 0, rx);
            g.addColorStop(0, "rgba(0,0,0,0.68)");
            g.addColorStop(0.7, "rgba(0,0,0,0.38)");
            g.addColorStop(1, "rgba(0,0,0,0)");
            m.fillStyle = g;
            m.beginPath();
            m.arc(0, 0, rx, 0, Math.PI * 2);
            m.fill();
            m.restore();
        }
        m.setTransform(1, 0, 0, 1, 0, 0);
    }
    function measure() {
        if (!opts.getDimBoxes)
            return;
        dimBoxes = opts.getDimBoxes();
        rebuildDimMask();
        if (reducedMotion.matches)
            draw(currentPal);
    }
    function resize() {
        const rect = canvas.getBoundingClientRect();
        const nw = Math.round(rect.width);
        const nh = Math.round(rect.height);
        const ndpr = readDpr();
        if (nw <= 0 || nh <= 0)
            return false;
        if (nw === W && nh === H && ndpr === dpr)
            return false;
        W = nw;
        H = nh;
        dpr = ndpr;
        canvas.width = Math.round(W * dpr);
        canvas.height = Math.round(H * dpr);
        backdropCache = {};
        cloudCache = {};
        buildScene();
        measure();
        draw(currentPal);
        return true;
    }
    function step(dt) {
        simTime += dt;
        // Lone ink skiff gliding serenely across the open river stretch
        if (skiff && W > 0) {
            const minX = W * 0.14;
            const maxX = W * (W < 640 ? 0.84 : 0.48);
            skiff.x += skiff.vx * dt;
            if (skiff.x > maxX) {
                skiff.x = maxX;
                skiff.vx = -Math.abs(skiff.vx);
            }
            else if (skiff.x < minX) {
                skiff.x = minX;
                skiff.vx = Math.abs(skiff.vx);
            }
            skiff.bobPhase += dt * 1.35;
            skiff.oarPhase += dt * 1.65;
            skiff.wakeTimer -= dt;
            if (skiff.wakeTimer <= 0) {
                skiff.wakeTimer = 1.9 + Math.random() * 1.4;
                const dir = skiff.vx >= 0 ? 1 : -1;
                addRipple(skiff.x - dir * 24 * skiff.scale, skiff.y + 4 * skiff.scale, 28 * skiff.scale, 0.18);
            }
        }
        if (simTime >= nextAmbientRipple && W > 0) {
            nextAmbientRipple = simTime + 2.2 + Math.random() * 2.6;
            addRipple(W * (0.14 + Math.random() * 0.72), waterY + 8 + Math.random() * Math.max(10, H - waterY - 22), 32 + Math.random() * 24, 0.16);
        }
        for (let i = ripples.length - 1; i >= 0; i--) {
            const rp = ripples[i];
            rp.age += dt;
            if (rp.age >= rp.life)
                ripples.splice(i, 1);
        }
        if (simTime >= nextEgret) {
            nextEgret = simTime + 15 + Math.random() * 14;
            spawnEgrets(false);
        }
        for (let i = egrets.length - 1; i >= 0; i--) {
            const e = egrets[i];
            e.x += e.vx * dt;
            e.y += e.vy * dt + Math.sin(simTime * 1.4 + e.wingPhase) * 1.5 * dt;
            e.wingPhase += e.wingSpeed * dt;
            if (e.x < -60 || e.x > W + 60)
                egrets.splice(i, 1);
        }
        // Continuous serene red plum petals drifting across the scroll
        if (simTime >= nextPetal) {
            nextPetal = simTime + 1.5 + Math.random() * 2.2;
            spawnPlumPetal(false);
        }
        for (let i = petals.length - 1; i >= 0; i--) {
            const p = petals[i];
            p.age += dt;
            p.x += (p.vx + Math.sin(p.age * 1.85 + p.phase) * 11) * dt;
            p.y += p.vy * dt;
            p.rot += p.rotVel * dt;
            p.flip += p.flipVel * dt;
            // When a falling plum petal lands on the river surface, stir a delicate ripple
            if (p.y >= waterY + 6 + (p.phase % 22)) {
                addRipple(p.x, p.y, 24 + Math.random() * 16, 0.2);
                petals.splice(i, 1);
                continue;
            }
            if (p.age >= p.life || p.x < -30 || p.x > W + 30) {
                petals.splice(i, 1);
            }
        }
    }
    function drawScrollingCloud(ribbon, yTop, bandH, speed, alpha) {
        const offset = ((simTime * speed) % W + W) % W;
        ctx.save();
        ctx.globalAlpha = alpha;
        ctx.drawImage(ribbon, offset - W, yTop, W, bandH);
        ctx.drawImage(ribbon, offset, yTop, W, bandH);
        ctx.restore();
    }
    /** Draw the lone ink-wash bamboo-canopy skiff with straw-hatted boatman (蓑笠孤舟). */
    function drawSkiff(sk, pal) {
        const dir = sk.vx >= 0 ? 1 : -1;
        const s = sk.scale;
        const bob = Math.sin(sk.bobPhase) * 1.4 * s;
        const pitch = Math.cos(sk.bobPhase * 0.85) * 0.022;
        const oarSway = Math.sin(sk.oarPhase) * 0.18;
        const bx = sk.x;
        const by = sk.y + bob;
        ctx.save();
        ctx.translate(bx, by);
        ctx.scale(dir, 1);
        ctx.rotate(pitch);
        // 1. Broken ink water reflection beneath the hull
        ctx.save();
        for (let i = 0; i < 4; i++) {
            const ry = (4.5 + i * 3.4) * s;
            const rw = (27 - i * 4.2) * s;
            const shift = Math.sin(simTime * 1.8 + i * 1.3) * 2.2 * s;
            ctx.fillStyle = rgba(pal.water, (0.2 - i * 0.04) * pal.washAlpha);
            ctx.beginPath();
            ctx.ellipse(shift, ry, rw, 1.2 * s, 0, 0, Math.PI * 2);
            ctx.fill();
        }
        ctx.restore();
        // 2. Slender upturned wooden hull (一叶扁舟)
        ctx.fillStyle = rgba(pal.deep, 0.72 * pal.inkAlpha);
        ctx.beginPath();
        ctx.moveTo(-30 * s, -2.5 * s);
        ctx.quadraticCurveTo(-20 * s, 4.6 * s, 0, 4.4 * s);
        ctx.quadraticCurveTo(22 * s, 4.2 * s, 32 * s, -4.5 * s);
        ctx.quadraticCurveTo(20 * s, 0.2 * s, 0, 0.4 * s);
        ctx.quadraticCurveTo(-18 * s, 0.5 * s, -30 * s, -2.5 * s);
        ctx.closePath();
        ctx.fill();
        // 3. Arched woven-bamboo canopy (乌篷船顶)
        ctx.fillStyle = rgba(pal.rich, 0.62 * pal.inkAlpha);
        ctx.beginPath();
        ctx.moveTo(-11 * s, 0.2 * s);
        ctx.quadraticCurveTo(-8 * s, -12.5 * s, 4 * s, -12.2 * s);
        ctx.quadraticCurveTo(13 * s, -11.5 * s, 15 * s, 0.2 * s);
        ctx.closePath();
        ctx.fill();
        // Canopy bamboo ribs
        ctx.strokeStyle = rgba(pal.deep, 0.45 * pal.inkAlpha);
        ctx.lineWidth = 0.85 * s;
        for (const rx of [-5, 1, 7]) {
            ctx.beginPath();
            ctx.moveTo(rx * s, 0);
            ctx.quadraticCurveTo((rx + 1.2) * s, -11.2 * s, (rx + 2.5) * s, -11.8 * s);
            ctx.stroke();
        }
        // 4. Straw-hatted boatman seated at the stern (蓑笠渔翁)
        // Cloak silhouette
        ctx.fillStyle = rgba(pal.deep, 0.72 * pal.inkAlpha);
        ctx.beginPath();
        ctx.moveTo(-21.5 * s, 0);
        ctx.quadraticCurveTo(-19 * s, -8.5 * s, -16 * s, -8.8 * s);
        ctx.quadraticCurveTo(-13.5 * s, -8.2 * s, -12.2 * s, 0);
        ctx.closePath();
        ctx.fill();
        // Iconic wide conical bamboo hat (箬笠)
        ctx.strokeStyle = rgba(pal.deep, 0.82 * pal.inkAlpha);
        ctx.lineWidth = 1.45 * s;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(-23.2 * s, -8.4 * s);
        ctx.quadraticCurveTo(-17.2 * s, -13.4 * s, -11.4 * s, -8.2 * s);
        ctx.stroke();
        // Gently dipping sculling oar (轻桨入水)
        ctx.save();
        ctx.translate(-16.5 * s, -4.5 * s);
        ctx.rotate(oarSway);
        ctx.strokeStyle = rgba(pal.rich, 0.68 * pal.inkAlpha);
        ctx.lineWidth = 1.05 * s;
        ctx.beginPath();
        ctx.moveTo(2.5 * s, -1.5 * s);
        ctx.lineTo(-15.5 * s, 10.5 * s);
        ctx.stroke();
        ctx.restore();
        // 5. Dark mode: warm amber fisherman's lantern under the bow canopy (孤舟渔火)
        if (pal.moon) {
            const lx = 15.8 * s;
            const ly = -5.2 * s;
            const glow = ctx.createRadialGradient(lx, ly, 0.5, lx, ly, 16 * s);
            glow.addColorStop(0, "rgba(246, 186, 108, 0.58)");
            glow.addColorStop(0.35, "rgba(232, 146, 76, 0.22)");
            glow.addColorStop(1, "rgba(232, 146, 76, 0)");
            ctx.fillStyle = glow;
            ctx.beginPath();
            ctx.arc(lx, ly, 16 * s, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = "rgba(255, 224, 158, 0.9)";
            ctx.beginPath();
            ctx.arc(lx, ly, 1.5 * s, 0, Math.PI * 2);
            ctx.fill();
            // Shimmering warm lantern reflection on dark river water
            for (let i = 0; i < 3; i++) {
                ctx.fillStyle = `rgba(242, 174, 96, ${(0.24 - i * 0.07).toFixed(2)})`;
                ctx.beginPath();
                ctx.ellipse(lx + Math.sin(simTime * 2.4 + i) * 1.8 * s, (6.5 + i * 3.8) * s, (4.8 - i * 1.1) * s, 0.95 * s, 0, 0, Math.PI * 2);
                ctx.fill();
            }
        }
        ctx.restore();
    }
    function draw(pal) {
        if (!W || !H)
            return;
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        let activeKey = isDark ? "dark" : "light";
        if (themeTrans) {
            const k = easeInOutSine(clamp((performance.now() - themeTrans.start) / themeTrans.duration, 0, 1));
            const fromKey = themeTrans.from === PALETTES.dark ? "dark" : "light";
            const toKey = themeTrans.to === PALETTES.dark ? "dark" : "light";
            activeKey = k < 0.5 ? fromKey : toKey;
            const fromBg = (backdropCache[fromKey] ?? (backdropCache[fromKey] = buildBackdrop(fromKey)));
            const toBg = (backdropCache[toKey] ?? (backdropCache[toKey] = buildBackdrop(toKey)));
            ctx.globalAlpha = 1 - k;
            ctx.drawImage(fromBg, 0, 0);
            ctx.globalAlpha = k;
            ctx.drawImage(toBg, 0, 0);
            ctx.globalAlpha = 1;
        }
        else {
            const bg = (backdropCache[activeKey] ?? (backdropCache[activeKey] = buildBackdrop(activeKey)));
            ctx.drawImage(bg, 0, 0);
        }
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        const clouds = ensureClouds(activeKey);
        // Drifting mountain mist
        drawScrollingCloud(clouds.far, H * 0.34, H * 0.42, 5.8, 0.82 * pal.washAlpha);
        // Distant ink egrets
        for (const bd of egrets) {
            const flap = Math.sin(bd.wingPhase) * bd.size * 0.44;
            ctx.save();
            ctx.translate(bd.x, bd.y);
            ctx.strokeStyle = rgba(pal.mid, bd.alpha * pal.inkAlpha);
            ctx.lineWidth = 1.15;
            ctx.lineCap = "round";
            ctx.beginPath();
            ctx.moveTo(-bd.size, -flap);
            ctx.quadraticCurveTo(-bd.size * 0.42, -bd.size * 0.32 - flap * 0.4, 0, 0);
            ctx.quadraticCurveTo(bd.size * 0.42, -bd.size * 0.32 - flap * 0.4, bd.size, -flap);
            ctx.stroke();
            ctx.restore();
        }
        // Lower drifting river mist
        drawScrollingCloud(clouds.near, H * 0.56, H * 0.32, 9.6, 0.68 * pal.washAlpha);
        // River ripples (including ripples where falling plum petals land & skiff wake)
        for (const rp of ripples) {
            const t = rp.age / rp.life;
            const rx = lerp(3, rp.maxR, easeInOutSine(t));
            const ry = rx * 0.24;
            const a = rp.alpha * (1 - t) * Math.sin(clamp(t * 4, 0, 1) * Math.PI * 0.5) * pal.washAlpha;
            if (a <= 0.005)
                continue;
            ctx.strokeStyle = rgba(pal.water, a);
            ctx.lineWidth = 0.9;
            ctx.beginPath();
            ctx.ellipse(rp.x, rp.y, rx, ry, 0, 0, Math.PI * 2);
            ctx.stroke();
        }
        // Lone bamboo-canopy skiff gliding across the plum-blossom river
        if (skiff)
            drawSkiff(skiff, pal);
        // Drifting tumbling red plum petals (暗香浮动，落红点水)
        const petalTones = [pal.plum, pal.plumMid, pal.plumSoft];
        for (const p of petals) {
            const fadeIn = clamp(p.age / 0.45, 0, 1);
            const fadeOut = clamp((p.life - p.age) / 1.5, 0, 1);
            const a = p.alpha * fadeIn * fadeOut * pal.inkAlpha;
            if (a <= 0.01)
                continue;
            const flipScale = clamp(Math.abs(Math.cos(p.flip)), 0.28, 1);
            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate(p.rot);
            ctx.fillStyle = rgba(petalTones[p.toneIdx], a);
            ctx.beginPath();
            ctx.ellipse(0, 0, p.size, p.size * 0.72 * flipScale, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.restore();
        }
        // Protect `[data-ink-dim]` text & map areas softly
        if (dimMaskCanvas) {
            ctx.save();
            ctx.setTransform(1, 0, 0, 1, 0, 0);
            ctx.globalCompositeOperation = "destination-out";
            ctx.drawImage(dimMaskCanvas, 0, 0, canvas.width, canvas.height);
            ctx.restore();
        }
    }
    function loop(now) {
        if (destroyed)
            return;
        rafId = requestAnimationFrame(loop);
        if (!visible || document.hidden) {
            lastFrameMs = now;
            return;
        }
        if (frameInterval > 0 && now - lastDrawMs < frameInterval - 1)
            return;
        lastDrawMs = now;
        const dt = lastFrameMs ? clamp((now - lastFrameMs) / 1000, 0.001, 0.06) : 1 / 30;
        lastFrameMs = now;
        let activePal = currentPal;
        if (themeTrans) {
            const k = clamp((now - themeTrans.start) / themeTrans.duration, 0, 1);
            activePal = blendPalette(themeTrans.from, themeTrans.to, easeInOutSine(k));
            if (k >= 1) {
                currentPal = themeTrans.to;
                activePal = currentPal;
                themeTrans = null;
            }
        }
        step(dt);
        draw(activePal);
    }
    const onPointerMove = (e) => {
        if (e.pointerType === "touch")
            return;
        const rect = canvas.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        if (x < 0 || y < 0 || x > rect.width || y > rect.height)
            return;
        // Stir river ripples when pointer glides across water
        if (y >= waterY - 8 && simTime - lastPtrRipple > 0.25) {
            lastPtrRipple = simTime;
            addRipple(x, y, 36 + Math.random() * 20, 0.24);
        }
        // Gently shake loose a plum petal when pointer brushes near any blossom cluster
        if (simTime - lastPtrPetal > 0.55) {
            for (const a of blossomAnchors) {
                if (Math.hypot(a.x - x, a.y - y) < 85) {
                    lastPtrPetal = simTime;
                    spawnPlumPetal(false, { x: a.x, y: a.y, vx: (x < W * 0.5 ? 1 : -1) * (14 + Math.random() * 14) });
                    break;
                }
            }
        }
    };
    const onVisibility = () => {
        if (!document.hidden)
            lastFrameMs = performance.now();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    const io = new IntersectionObserver((entries) => {
        visible = entries[0]?.isIntersecting ?? true;
        if (visible)
            lastFrameMs = performance.now();
    }, { threshold: 0 });
    io.observe(canvas);
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    resize();
    if (!reducedMotion.matches)
        rafId = requestAnimationFrame(loop);
    return {
        canvas,
        setTheme(dark, duration = 0) {
            if (dark === isDark && !themeTrans)
                return;
            const next = PALETTES[dark ? "dark" : "light"];
            isDark = dark;
            if (duration > 0 && !reducedMotion.matches) {
                themeTrans = { from: currentPal, to: next, start: performance.now(), duration };
            }
            else {
                themeTrans = null;
                currentPal = next;
                draw(currentPal);
            }
        },
        breeze(at) {
            if (reducedMotion.matches)
                return;
            const rect = canvas.getBoundingClientRect();
            const lx = at ? clamp(at.x - rect.left, 40, W - 40) : W * 0.5;
            addRipple(lx, Math.max(waterY + 12, H * 0.85), 68, 0.3);
            for (let i = 0; i < 3; i++)
                spawnPlumPetal(false);
        },
        measure,
        sync() {
            if (destroyed)
                return;
            if (!resize()) {
                measure();
                if (W > 0 && H > 0)
                    draw(currentPal);
            }
        },
        destroy() {
            destroyed = true;
            cancelAnimationFrame(rafId);
            ro.disconnect();
            io.disconnect();
            window.removeEventListener("pointermove", onPointerMove);
            document.removeEventListener("visibilitychange", onVisibility);
        },
    };
}

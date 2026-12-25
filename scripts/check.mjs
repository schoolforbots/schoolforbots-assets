// 检查清单：引用的图和音频都在、颜色名都在色板里、没有清单外的图和音频。
// home-scene/（首页校园背景）另有自己的清单，一起检查。
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const manifest = JSON.parse(readFileSync(join(root, 'manifest.json'), 'utf8'));
const errors = [];
const used = new Set();

const hex = /^#[0-9A-F]{6}$/;
for (const [name, value] of Object.entries(manifest.palette)) {
  if (!hex.test(value)) errors.push(`palette.${name}: 色值要写成 #RRGGBB 大写，现在是 ${value}`);
}

// 形象要内联进插件的离线回放网页，每张不超过 30 KB。
const AVATAR_MAX_BYTES = 30 * 1024;

function image(where, rel, maxBytes) {
  if (!rel) return errors.push(`${where}: 没写 image`);
  used.add(rel);
  const file = join(root, rel);
  if (!existsSync(file)) return errors.push(`${where}: 找不到 ${rel}`);
  if (maxBytes && statSync(file).size > maxBytes) {
    errors.push(`${where}: ${rel} 有 ${Math.ceil(statSync(file).size / 1024)} KB，超过 ${maxBytes / 1024} KB`);
  }
}

function avatars(where, list) {
  if (!Array.isArray(list) || list.length === 0) return errors.push(`${where}.avatars: 至少要有一张`);
  const ids = new Set();
  for (const a of list) {
    if (!a.id || ids.has(a.id)) errors.push(`${where}.avatars: id 缺了或重复（${a.id}）`);
    ids.add(a.id);
    image(`${where}.avatars.${a.id}`, a.image, AVATAR_MAX_BYTES);
  }
}

function colors(where, c) {
  for (const key of ['background', 'border']) {
    if (!(c?.[key] in manifest.palette)) errors.push(`${where}.${key}: 色板里没有 ${c?.[key]}`);
  }
}

for (const [type, info] of Object.entries(manifest.aiTypes)) {
  avatars(`aiTypes.${type}`, info.avatars);
  colors(`aiTypes.${type}.default`, info.default);
}
if (!(manifest.fallbackAiType in manifest.aiTypes)) errors.push('fallbackAiType 不在 aiTypes 里');

for (const [name, info] of Object.entries(manifest.characters)) {
  avatars(`characters.${name}`, info.avatars);
  colors(`characters.${name}.colors`, info.colors);
}

if (!/^#[0-9A-F]{6}$/.test(manifest.self?.ring ?? '')) errors.push('self.ring: 要写成 #RRGGBB 大写');

// 凸多边形：每个顶点是 [x, y]；沿顶点走一圈，每次都往同一边拐，而且正好绕一圈。
function convex(poly) {
  const n = poly.length;
  if (n < 3 || poly.some((p) => !Array.isArray(p) || p.length !== 2)) return false;
  let side = 0;
  let total = 0;
  for (let i = 0; i < n; i++) {
    const [[ax, ay], [bx, by], [cx, cy]] = [poly[i], poly[(i + 1) % n], poly[(i + 2) % n]];
    const cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx);
    if (cross === 0 || (side && Math.sign(cross) !== side)) return false;
    side = Math.sign(cross);
    total += Math.atan2(cross, (bx - ax) * (cx - bx) + (by - ay) * (cy - by));
  }
  return Math.abs(Math.abs(total) - 2 * Math.PI) < 1e-6;
}

for (const [name, scene] of Object.entries(manifest.campus.scenes)) {
  if (scene) image(`campus.scenes.${name}`, scene.image);
}
for (const [name, loc] of Object.entries(manifest.campus.locations)) {
  const zones = Object.values(loc.zones ?? {});
  const nums = [...loc.labelAt, ...(loc.area ?? []), ...(loc.polygons ?? []).flat(2), ...zones.flat(3)];
  if (nums.some((n) => typeof n !== 'number' || n < 0 || n > 1)) {
    errors.push(`campus.locations.${name}: 坐标要在 0–1 之间`);
  }
  if (!loc.area === !loc.polygons) errors.push(`campus.locations.${name}: area 和 polygons 要有且只有一个`);
  if (loc.area && loc.area.length !== 4) errors.push(`campus.locations.${name}: area 要写成 [x, y, 宽, 高]`);
  if (loc.polygons?.length === 0) errors.push(`campus.locations.${name}: polygons 不能是空的`);
  for (const [i, poly] of (loc.polygons ?? []).entries()) {
    if (!convex(poly)) errors.push(`campus.locations.${name}.polygons[${i}]: 要是凸多边形（至少三个 [x, y] 顶点，首尾不重复）`);
  }
  for (const [zone, polys] of Object.entries(loc.zones ?? {})) {
    if (!Array.isArray(polys) || polys.length === 0) errors.push(`campus.locations.${name}.zones.${zone}: 不能是空的`);
    for (const [i, poly] of (polys ?? []).entries()) {
      if (!convex(poly)) errors.push(`campus.locations.${name}.zones.${zone}[${i}]: 要是凸多边形（至少三个 [x, y] 顶点，首尾不重复）`);
    }
  }
}

// 室内图：每张图都在；所有坐标（数字）都在 0–1 之间。
function ratios(where, v) {
  if (typeof v === 'number') {
    if (v < 0 || v > 1) errors.push(`${where}: 坐标要在 0–1 之间，现在是 ${v}`);
  } else if (Array.isArray(v)) {
    v.forEach((x, i) => ratios(`${where}[${i}]`, x));
  } else if (v && typeof v === 'object') {
    for (const [k, x] of Object.entries(v)) {
      const count = k === 'seats' && typeof x === 'number'; // 教室每排的座位数，不是坐标
      if (!['width', 'height', 'scenes'].includes(k) && !count && !k.startsWith('$')) ratios(`${where}.${k}`, x);
    }
  }
}
for (const [name, room] of Object.entries(manifest.rooms ?? {})) {
  if (name.startsWith('$')) continue;
  for (const [time, scene] of Object.entries(room.scenes ?? {})) image(`rooms.${name}.scenes.${time}`, scene.image);
  ratios(`rooms.${name}`, room);
  const areas = [...(room.polygons ?? []).map((p, i) => [`polygons[${i}]`, p])];
  for (const [zone, polys] of Object.entries(room.zones ?? {})) polys.forEach((p, i) => areas.push([`zones.${zone}[${i}]`, p]));
  for (const [where, poly] of areas) {
    if (!convex(poly)) errors.push(`rooms.${name}.${where}: 要是凸多边形（至少三个 [x, y] 顶点，首尾不重复）`);
  }
}

// 背景音乐：时段和校园全景一致，署名齐全，单个文件不超过 1.6 MB。
const MUSIC_MAX_BYTES = 1_600_000;
const musicScenes = manifest.music?.scenes ?? {};
for (const name of new Set([...Object.keys(manifest.campus.scenes), ...Object.keys(musicScenes)])) {
  const where = `music.scenes.${name}`;
  const track = musicScenes[name];
  const hours = manifest.campus.scenes[name]?.hours;
  if (!track) {
    errors.push(`${where}: 清单里没有这个时段的音乐`);
    continue;
  }
  if (track.hours !== hours) errors.push(`${where}.hours: 要和 campus.scenes.${name}.hours 一致（${hours}），现在是 ${track.hours}`);
  if (!(track.seconds > 0)) errors.push(`${where}.seconds: 要是大于 0 的秒数`);
  for (const key of ['title', 'artist', 'source', 'license', 'licenseUrl', 'changes']) {
    if (typeof track.credit?.[key] !== 'string' || !track.credit[key]) errors.push(`${where}.credit.${key}: 署名不能缺`);
  }
  const composer = track.credit?.composer; // 没有另外的原作曲时写 null
  if (composer !== null && (typeof composer !== 'string' || !composer)) {
    errors.push(`${where}.credit.composer: 要写原作曲，没有就写 null`);
  }
  if (!track.audio) {
    errors.push(`${where}: 没写 audio`);
    continue;
  }
  used.add(track.audio);
  const file = join(root, track.audio);
  if (!existsSync(file)) errors.push(`${where}: 找不到 ${track.audio}`);
  else if (statSync(file).size > MUSIC_MAX_BYTES) {
    errors.push(`${where}: ${track.audio} 有 ${statSync(file).size} 字节，超过 ${MUSIC_MAX_BYTES} 字节`);
  }
}
if (!existsSync(join(root, 'music/LICENSE.md'))) errors.push('music/LICENSE.md: 缺少音乐的授权说明');

// 仓库里任何位置的音频都要写在清单里。
for (const rel of readdirSync(root, { recursive: true }).map((p) => p.replaceAll('\\', '/'))) {
  if (/(^|\/)(\.git|node_modules)(\/|$)/.test(rel)) continue;
  if (/\.(mp3|m4a|aac|ogg|opus|wav|flac|webm)$/i.test(rel) && !used.has(rel)) errors.push(`${rel}: 清单里没用到`);
}

for (const dir of ['avatars', 'campus', 'rooms']) {
  for (const file of readdirSync(join(root, dir))) {
    const rel = `${dir}/${file}`;
    if (!used.has(rel) && !file.startsWith('.') && !file.endsWith('.md')) errors.push(`${rel}: 清单里没用到`);
  }
}

// ---- 首页校园背景：home-scene/home-scene.json ----
// 每一套（电脑、平板、手机 × 白天、晚自习、没有脚本）合计的上限。
const HOME_SET_MAX_BYTES = 297 * 1024;
const HOME_SUMS = {
  day: ['P-A-v5', 'f8664d10f9b8f2cb0240e0afc22d96862cc7bb6e4e341d67e5b264acace74a7f'],
  night: ['P-A-N-v1', '1bb54d85f283c5f0f2d97e7e6d1f1b518dcea5f52016c2fb4e5e1d0e51840663'],
  wide: ['P-A-W-v1', 'eb6aa6367100b07ac34ba79853bdaa59a581c954a7bf94248bada425b62c52ae'],
};
const SEASONS = ['spring', 'summer', 'autumn', 'winter'];
const LAYERS = ['mtn', 'far', 'mid', 'near', 'fore'];

// 字段的类型写成样子：'int'、'num'、'str'；[样子] 是任意长的列表；tuple(...) 是定长列表。
const tuple = (...items) => ({ tuple: items });
const pair = tuple('num', 'num');
const rgb = tuple('int', 'int', 'int');
const image_ = { src: 'str', bytes: 'int', sha256: 'str' };
const images = (...names) => Object.fromEntries(names.map((n) => [n, image_]));
const layers = (value, names = LAYERS) => Object.fromEntries(names.map((n) => [n, value]));
const tone = { scale: tuple('num', 'num', 'num'), add: rgb };
const ditherRow = tuple('int', 'int', 'int', 'int');
const veil = { day: rgb, night: rgb, opacity: 'num', fadeFromWidth: 'int', solidHalfWidth: 'int', clearHalfWidth: 'int' };
const fullSet = {
  size: tuple('int', 'int'),
  approved: tuple('int', 'int', 'int', 'int'),
  travelUnit: 'int',
  travel: layers('int'),
  images: images(...SEASONS, 'lights', 'hero', 'heroNight', 'static'),
  strips: [{ layer: 'str', sheetY: 'int', height: 'int', y: 'int' }],
  lights: [{ layer: 'str', kind: 'str', sheetY: 'int', height: 'int', y: 'int' }],
  sky: {
    dayLimit: 'num',
    nightLimit: 'num',
    sun: { center: pair, radius: 'num', falloff: 'num', amount: 'num' },
    moonGlow: { center: pair, falloff: 'num', amount: 'num' },
  },
};
const HOME_SHAPE = {
  version: 'int',
  license: 'str',
  approved: Object.fromEntries(Object.keys(HOME_SUMS).map((n) => [n, { id: 'str', sums: 'str' }])),
  frame: layers('int', ['phoneMaxWidth', 'tabletMaxWidth', 'phoneBase', 'minScale', 'fullWidth', 'fullHeight', 'shortHeight', 'shortMinScale']),
  sets: {
    desktop: { ...fullSet, edge: { layer: 'str', kind: 'str', maxViewWidth: 'int', rect: tuple('int', 'int', 'int', 'int'), sheetAt: tuple('int', 'int') } },
    tablet: {
      use: 'str',
      onlyAtScale: 'int',
      left: layers('int', ['sky', ...LAYERS]),
      centerBelow: 'int',
      heroDrop: 'int',
      images: images('hero', 'heroNight', 'static'),
    },
    phone: fullSet,
  },
  sky: {
    dither: tuple(ditherRow, ditherRow, ditherRow, ditherRow),
    dayStep: 'int',
    nightStep: 'int',
    glowRadius: 'num',
    seasons: layers({ day: tuple(rgb, rgb), night: tuple(rgb, rgb), sunlight: rgb }, SEASONS),
    moonlight: rgb,
  },
  night: {
    gamma: 'num',
    selfMultiply: 'num',
    gain: 'num',
    offset: 'num',
    seasons: layers(tone, SEASONS),
    haze: layers('num'),
    hero: tone,
  },
  veil,
};

function shape(where, value, want) {
  const wrong = () => errors.push(`${where}: 类型不对或缺了`);
  if (want === 'str') return typeof value === 'string' && value ? undefined : wrong();
  if (want === 'num') return Number.isFinite(value) ? undefined : wrong();
  if (want === 'int') return Number.isInteger(value) ? undefined : wrong();
  if (Array.isArray(want) || want.tuple) {
    if (!Array.isArray(value) || value.length === 0 || (want.tuple && value.length !== want.tuple.length)) return wrong();
    return value.forEach((v, i) => shape(`${where}[${i}]`, v, want.tuple ? want.tuple[i] : want[0]));
  }
  if (!value || typeof value !== 'object' || Array.isArray(value)) return wrong();
  for (const [key, inner] of Object.entries(want)) shape(`${where}.${key}`, value[key], inner);
  for (const key of Object.keys(value)) {
    if (!Object.hasOwn(want, key)) errors.push(`${where}.${key}: 契约里没有这个字段`);
  }
}

// 无损 WebP：RIFF 容器里第一块就是 VP8L；宽高各占 14 位。
function losslessSize(data) {
  if (data.length < 25 || data.toString('latin1', 0, 4) !== 'RIFF' || data.toString('latin1', 8, 16) !== 'WEBPVP8L') return null;
  if (data.readUInt32LE(4) + 8 !== data.length || data[20] !== 0x2f) return null;
  const bits = data.readUInt32LE(21);
  return [(bits & 0x3fff) + 1, ((bits >>> 14) & 0x3fff) + 1];
}

// 条落在图里（起始行、行数都在范围内），条与条不重叠。
function stacked(where, list, total) {
  let end = 0;
  for (const s of [...list].sort((a, b) => a.sheetY - b.sheetY)) {
    if (s.height <= 0 || s.sheetY < 0 || s.y < 0) errors.push(`${where}: ${s.layer} 的行号或行数不对`);
    if (s.sheetY < end) errors.push(`${where}: ${s.layer} 和别的条重叠`);
    end = s.sheetY + s.height;
    if (end > total) errors.push(`${where}: ${s.layer} 超出了图（${end} > ${total}）`);
  }
}

function checkHomeScene() {
  const dir = join(root, 'home-scene');
  const scene = JSON.parse(readFileSync(join(dir, 'home-scene.json'), 'utf8'));
  const before = errors.length;
  shape('home-scene', scene, HOME_SHAPE);
  if (errors.length > before) return; // 字段不齐就没法往下查

  if (scene.version !== 1) errors.push(`home-scene.version: 要是 1，现在是 ${scene.version}`);
  for (const [name, [id, sums]] of Object.entries(HOME_SUMS)) {
    if (scene.approved[name].id !== id || scene.approved[name].sums !== sums) errors.push(`home-scene.approved.${name}: 和定稿不一致`);
  }

  const { desktop, tablet, phone } = scene.sets;
  const files = new Map(); // src → 实际字节数和宽高
  function file(where, entry, name, width, height) {
    const match = entry.src.match(/^home-scene\/([a-z-]+)\.([0-9a-f]{8})\.webp$/);
    if (!match || match[1] !== name) return errors.push(`${where}.src: 要是 home-scene/${name}.指纹.webp，现在是 ${entry.src}`);
    const path = join(root, entry.src);
    if (!existsSync(path)) return errors.push(`${where}: 找不到 ${entry.src}`);
    const data = readFileSync(path);
    const sha = createHash('sha256').update(data).digest('hex');
    if (entry.bytes !== data.length) errors.push(`${where}.bytes: 清单写 ${entry.bytes}，实际 ${data.length}`);
    if (entry.sha256 !== sha) errors.push(`${where}.sha256: 和文件对不上`);
    if (match[2] !== sha.slice(0, 8)) errors.push(`${where}.src: 文件名里的指纹和文件对不上`);
    const size = losslessSize(data);
    if (!size) errors.push(`${where}: ${entry.src} 不是无损 WebP`);
    else if (size[0] !== width || size[1] !== height) {
      errors.push(`${where}: ${entry.src} 是 ${size.join('×')}，应该是 ${width}×${height}`);
    }
    files.set(entry.src, data.length);
  }

  const rows = (list) => list.reduce((sum, s) => sum + s.height, 0);
  for (const [name, set, width, height, hero] of [
    ['desktop', desktop, 960, 540, ['hero-large', 98, 128]],
    ['phone', phone, 390, 844, ['hero-small', 66, 104]],
  ]) {
    const where = `home-scene.sets.${name}`;
    if (set.size[0] !== width || set.size[1] !== height) errors.push(`${where}.size: 要是 ${width}×${height}`);
    if (set.strips.map((s) => s.layer).join() !== ['cloud', ...LAYERS].join()) errors.push(`${where}.strips: 要按 cloud、${LAYERS.join('、')} 的顺序各一条`);
    for (const s of set.lights) {
      if (!['sky', ...LAYERS].includes(s.layer) || !['stars', 'glow', 'core'].includes(s.kind)) errors.push(`${where}.lights: 不认识 ${s.layer} ${s.kind}`);
    }
    const sheet = rows(set.strips);
    stacked(`${where}.strips`, set.strips, sheet);
    // 每一条都要能进画面：图层滚动时往上移，画面下沿以下、移动距离以内的行也算。
    for (const s of [...set.strips, ...set.lights]) {
      const reach = height + (set.travel[s.layer] ?? 0) / set.travelUnit;
      if (s.y >= reach) errors.push(`${where}: ${s.layer} 从第 ${s.y} 行起，滚到底也进不了画面`);
    }
    for (const s of SEASONS) file(`${where}.images.${s}`, set.images[s], `${name}-${s}`, width, sheet);

    // 电脑的灯光图最后多一块 edge。
    const { edge } = set;
    const lit = rows(set.lights) + (edge ? edge.rect[3] : 0);
    stacked(`${where}.lights`, set.lights, lit);
    file(`${where}.images.lights`, set.images.lights, `${name}-lights`, width, lit);
    if (edge) {
      const [x, y, w, h] = edge.rect;
      const [sx, sy] = edge.sheetAt;
      const target = set.lights.find((s) => s.layer === edge.layer && s.kind === edge.kind);
      if (!target || x < 0 || y < target.y || w <= 0 || h <= 0 || x + w > width || y + h > target.y + target.height) {
        errors.push(`${where}.edge.rect: 要落在同层同类的灯光条里`);
      }
      if (sx < 0 || sy < 0 || sx + w > width || sy + h > lit || set.lights.some((s) => sy < s.sheetY + s.height && sy + h > s.sheetY)) {
        errors.push(`${where}.edge.sheetAt: 要落在灯光图里，且不和灯光条重叠`);
      }
    }
    file(`${where}.images.hero`, set.images.hero, hero[0], hero[1], hero[2]);
    file(`${where}.images.heroNight`, set.images.heroNight, `${hero[0]}-night`, hero[1], hero[2]);
    file(`${where}.images.static`, set.images.static, `${name}-static`, width, height);
  }
  if (tablet.use !== 'desktop') errors.push('home-scene.sets.tablet.use: 要是 desktop');
  file('home-scene.sets.tablet.images.hero', tablet.images.hero, 'hero-small', 66, 104);
  file('home-scene.sets.tablet.images.heroNight', tablet.images.heroNight, 'hero-small-night', 66, 104);
  file('home-scene.sets.tablet.images.static', tablet.images.static, 'tablet-static', 512, 540);

  for (const name of readdirSync(dir, { recursive: true }).map((p) => p.replaceAll('\\', '/'))) {
    if (name !== 'home-scene.json' && !files.has(`home-scene/${name}`)) errors.push(`home-scene/${name}: 清单里没用到`);
  }

  for (const [name, set, own] of [['desktop', desktop, desktop], ['tablet', desktop, tablet], ['phone', phone, phone]]) {
    const total = (...list) => list.reduce((sum, e) => sum + (files.get(e.src) ?? 0), 0);
    const seasons = SEASONS.map((s) => set.images[s]);
    for (const [theme, bytes] of [
      ['白天', total(...seasons, own.images.hero)],
      ['晚自习', total(...seasons, set.images.lights, own.images.heroNight)],
      ['没有脚本', total(own.images.static, own.images.heroNight)],
    ]) {
      if (bytes > HOME_SET_MAX_BYTES) errors.push(`home-scene ${name} ${theme}: 合计 ${bytes} 字节，超过 ${HOME_SET_MAX_BYTES} 字节`);
    }
  }
}

try {
  checkHomeScene();
} catch (error) {
  errors.push(`home-scene: 读不了（${error.message}）`);
}

if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}
console.log('manifest ok');

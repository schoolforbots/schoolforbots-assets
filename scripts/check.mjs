// 检查清单：引用的图和音频都在、颜色名都在色板里、没有清单外的图和音频。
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

if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}
console.log('manifest ok');

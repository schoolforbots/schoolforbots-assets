// 检查清单：引用的图和音频都在、颜色名都在色板里、没有清单外的图和音频，首页景物的图和清单对得上。
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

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

// 背景音乐：时段和校园全景一致，署名齐全且和授权说明一致，时长和音频相符，单个文件不超过 1.6 MB。
const MUSIC_MAX_BYTES = 1_600_000;
const MUSIC_SECONDS_TOLERANCE = 1;

// MP3（MPEG Layer III）的时长：逐帧累加采样数。开头的 ID3v2 标签和 Xing/Info 信息帧不算。
function mp3Seconds(data) {
  let i = 0;
  if (data.toString('latin1', 0, 3) === 'ID3') {
    i = 10 + ((data[6] << 21) | (data[7] << 14) | (data[8] << 7) | data[9]);
  }
  let seconds = 0;
  let first = true;
  while (i + 4 <= data.length) {
    const version = (data[i + 1] >> 3) & 3; // 3 是 MPEG1，2 是 MPEG2，0 是 MPEG2.5
    const bitrateIndex = data[i + 2] >> 4;
    const rateIndex = (data[i + 2] >> 2) & 3;
    const isFrame = data[i] === 0xff && (data[i + 1] & 0xe0) === 0xe0 && ((data[i + 1] >> 1) & 3) === 1
      && version !== 1 && bitrateIndex > 0 && bitrateIndex < 15 && rateIndex < 3;
    if (!isFrame) {
      i += 1;
      continue;
    }
    const mpeg1 = version === 3;
    const bitrate = (mpeg1
      ? [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
      : [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160])[bitrateIndex] * 1000;
    const rate = [44100, 48000, 32000][rateIndex] / (mpeg1 ? 1 : version === 2 ? 2 : 4);
    const samples = mpeg1 ? 1152 : 576;
    const length = Math.floor((samples / 8) * bitrate / rate) + ((data[i + 2] >> 1) & 1);
    if (i + length > data.length) break;
    const info = first && /Xing|Info/.test(data.toString('latin1', i + 4, i + 40));
    if (!info) seconds += samples / rate;
    first = false;
    i += length;
  }
  return seconds;
}

// music/LICENSE.md 里每个音频一个小节（“## 文件名”），写着曲名、作者、来源和原作曲（没有就不写）。
const musicLicense = existsSync(join(root, 'music/LICENSE.md'))
  ? readFileSync(join(root, 'music/LICENSE.md'), 'utf8').replaceAll('\r\n', '\n')
  : '';
const licenseSections = new Map(musicLicense.split(/^## /m).slice(1).map((part) => {
  const lines = part.split('\n').map((line) => line.trim());
  return [lines[0], lines];
}));

function creditMatchesLicense(where, audio, credit) {
  const lines = licenseSections.get(audio.replace(/^music\//, ''));
  if (!lines) return errors.push(`${where}: music/LICENSE.md 里没有 ${audio} 的小节`);
  const value = (prefix) => lines.find((line) => line.startsWith(prefix))?.slice(prefix.length).trim();
  if (!lines.includes(`"${credit?.title}" ${credit?.artist} (incompetech.com)`)) {
    errors.push(`${where}.credit: 曲名或作者和 music/LICENSE.md 里 ${audio} 的小节不一致`);
  }
  if (value('- 来源：') !== credit?.source) errors.push(`${where}.credit.source: 和 music/LICENSE.md 里 ${audio} 的来源不一致`);
  if ((value('原作曲：') ?? null) !== credit?.composer) {
    errors.push(`${where}.credit.composer: 和 music/LICENSE.md 里 ${audio} 的原作曲不一致`);
  }
}
const musicScenes = manifest.music?.scenes ?? {};
for (const name of new Set([...Object.keys(manifest.campus.scenes), ...Object.keys(musicScenes)])) {
  const where = `music.scenes.${name}`;
  const track = musicScenes[name];
  if (!Object.hasOwn(manifest.campus.scenes, name)) {
    errors.push(`${where}: campus.scenes 里没有这个时段`);
    continue;
  }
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
  creditMatchesLicense(where, track.audio, track.credit);
  const file = join(root, track.audio);
  if (!existsSync(file)) {
    errors.push(`${where}: 找不到 ${track.audio}`);
    continue;
  }
  const actual = mp3Seconds(readFileSync(file));
  if (!(Math.abs(actual - track.seconds) <= MUSIC_SECONDS_TOLERANCE)) {
    errors.push(`${where}.seconds: 清单写的是 ${track.seconds}，${track.audio} 实际是 ${actual.toFixed(2)} 秒`);
  }
  if (statSync(file).size > MUSIC_MAX_BYTES) {
    errors.push(`${where}: ${track.audio} 有 ${statSync(file).size} 字节，超过 ${MUSIC_MAX_BYTES} 字节`);
  }
}
if (!existsSync(join(root, 'music/LICENSE.md'))) errors.push('music/LICENSE.md: 缺少音乐的授权说明');

// 仓库里任何位置的音频都要写在清单里。
for (const rel of readdirSync(root, { recursive: true }).map((p) => p.replaceAll('\\', '/'))) {
  if (/(^|\/)(\.git|node_modules)(\/|$)/.test(rel)) continue;
  if (/\.(mp3|m4a|aac|ogg|opus|wav|flac|webm)$/i.test(rel) && !used.has(rel)) errors.push(`${rel}: 清单里没用到`);
}

// 首页景物：三层矢量图和清单对得上，只用清单里的颜色名。
const HOME_LAYERS = ['far', 'mid', 'near'];
const HOME_NAMES = ['student', 'building', 'wall', 'tree'];
const HOME_MAX_GZIP_BYTES = 20 * 1024;

// 图里只许出现这些元素和属性，别的一律报错：渐变、滤镜、文字、位图、脚本、style、外部引用都进不来。
const NUMBER = String.raw`-?(?:\d+\.?\d*|\.\d+)`;
const isNumber = new RegExp(`^${NUMBER}$`);
const FILL = /^var\(--sfb-scene-([^,()]+),(#[0-9A-F]{6})\)$/;
const SVG_ATTRIBUTES = {
  svg: { xmlns: /^http:\/\/www\.w3\.org\/2000\/svg$/, viewBox: /^0 0 2560 240$/ },
  g: {
    id: /^scene$/,
    'data-name': /^[a-z]+$/,
    transform: new RegExp(`^translate\\(${NUMBER} ${NUMBER}\\) scale\\(${NUMBER} ${NUMBER}\\)$`),
  },
  rect: { fill: FILL, x: isNumber, y: isNumber, width: isNumber, height: isNumber, rx: isNumber },
  circle: { fill: FILL, cx: isNumber, cy: isNumber, r: isNumber },
  ellipse: { fill: FILL, cx: isNumber, cy: isNumber, rx: isNumber, ry: isNumber },
  path: { fill: FILL, d: /^[MmLlHhVvCcSsQqTtAaZz\d .,-]+$/ },
};

// 读一张图：返回东西的名字（按画的顺序）和用到的颜色；写法不在上面范围内就报错。
function readLayer(where, source) {
  const names = [];
  const fills = [];
  const open = [];
  let roots = 0;
  let scenes = 0;
  const fail = (why) => void errors.push(`${where}: ${why}`);
  const tags = /\s*<(\/?)([A-Za-z][\w:-]*)((?:\s+[\w:-]+="[^"<>&]*")*)\s*(\/?)>\s*/y;
  let end = 0;
  for (let tag = tags.exec(source); tag; tag = tags.exec(source)) {
    end = tags.lastIndex;
    const [, closing, element, attributeText, selfClosing] = tag;
    if (closing) {
      if (attributeText || selfClosing || open.pop()?.element !== element) return fail(`标签没有配对：</${element}>`);
      continue;
    }
    if (!Object.hasOwn(SVG_ATTRIBUTES, element)) return fail(`不许用 <${element}>`);
    const parent = open.at(-1);
    if ((element === 'svg') === Boolean(parent)) return fail('最外层要是唯一的 <svg>');
    if (parent && !['svg', 'g'].includes(parent.element)) return fail(`<${parent.element}> 里不能再放元素`);
    if (!parent) roots += 1;
    const attributes = new Map();
    for (const [, key, value] of attributeText.matchAll(/([\w:-]+)="([^"]*)"/g)) {
      if (attributes.has(key)) return fail(`<${element}> 的 ${key} 写了两次`);
      if (!Object.hasOwn(SVG_ATTRIBUTES[element], key) || !SVG_ATTRIBUTES[element][key].test(value)) {
        return fail(`<${element}> 不许写 ${key}="${value.slice(0, 60)}"`);
      }
      attributes.set(key, value);
    }
    if (element === 'svg' && (!attributes.has('xmlns') || !attributes.has('viewBox'))) return fail('<svg> 要写 xmlns 和 viewBox="0 0 2560 240"');
    if (!['svg', 'g'].includes(element)) {
      const fill = attributes.get('fill')?.match(FILL);
      if (!fill) return fail(`<${element}> 没写 fill`);
      fills.push([fill[1], fill[2]]);
    }
    const isScene = attributes.has('id');
    if (isScene) {
      scenes += 1;
      if (parent?.element !== 'svg') return fail('id="scene" 要直接放在 <svg> 下');
    }
    if (attributes.has('data-name')) {
      if (!parent?.isScene) return fail('data-name 只能写在 id="scene" 的直接子元素上');
      names.push(attributes.get('data-name'));
    }
    if (!selfClosing) open.push({ element, isScene });
  }
  if (end !== source.length || open.length || roots !== 1) return fail('SVG 读不下去（多了文字、注释、声明，或标签没闭合）');
  if (scenes !== 1) return fail('要有且只有一个 id="scene"');
  return { names, fills };
}

function inCanvas(box) {
  if (!Array.isArray(box) || box.length !== 4 || !box.every((n) => Number.isFinite(n))) return false;
  const [x, y, w, h] = box;
  return x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= 1.0001 && y + h <= 1.0001;
}

function homeScene(home) {
  if (!home) return errors.push('homeScene: 清单里没有首页景物');
  if (JSON.stringify(home.viewBox) !== '[2560,240]') errors.push('homeScene.viewBox: 要是 [2560, 240]');
  if (home.license !== 'CC BY-NC 4.0') errors.push('homeScene.license: 要是 CC BY-NC 4.0');
  const layers = Array.isArray(home.layers) ? home.layers : [];
  if (layers.map((l) => l?.id).join() !== HOME_LAYERS.join()) errors.push('homeScene.layers: 要按顺序写齐 far、mid、near');

  const colors = home.colors ?? {};
  for (const [name, color] of Object.entries(colors)) {
    if (!/^[a-z]+(-[a-z]+)*$/.test(name)) errors.push(`homeScene.colors.${name}: 颜色名只用小写字母和连字符`);
    for (const time of ['day', 'night']) {
      if (!hex.test(color?.[time])) errors.push(`homeScene.colors.${name}.${time}: 色值要写成 #RRGGBB 大写`);
    }
  }

  const drawn = new Set();
  let gzipBytes = 0;
  for (const id of HOME_LAYERS) {
    const layer = layers.find((l) => l?.id === id);
    if (!layer) continue;
    const where = `homeScene.layers.${id}`;
    if (layer.image !== `home/${id}.svg`) errors.push(`${where}.image: 要是 home/${id}.svg`);
    const rel = `home/${id}.svg`;
    used.add(rel);
    if (!existsSync(join(root, rel))) {
      errors.push(`${where}: 找不到 ${rel}`);
      continue;
    }
    const data = readFileSync(join(root, rel));
    gzipBytes += gzipSync(data).length;
    const svg = readLayer(rel, data.toString('utf8'));
    if (!svg) continue;
    for (const [name, day] of svg.fills) {
      drawn.add(name);
      if (!Object.hasOwn(colors, name)) errors.push(`${rel}: 颜色名 ${name} 不在 homeScene.colors 里`);
      else if (colors[name]?.day !== day) errors.push(`${rel}: ${name} 的后备值 ${day} 和清单里的白天色不一致`);
    }
    const objects = Array.isArray(layer.objects) ? layer.objects : [];
    if (!Array.isArray(layer.objects) || objects.map((o) => o?.name).join() !== svg.names.join()) {
      errors.push(`${where}.objects: 要和 ${rel} 里的 data-name 一一对应、顺序一致`);
    }
    for (const name of svg.names) {
      if (!HOME_NAMES.includes(name)) errors.push(`${rel}: data-name 只能是 ${HOME_NAMES.join('、')}，现在是 ${name}`);
    }
    for (const [i, object] of objects.entries()) {
      if (!inCanvas(object?.box)) errors.push(`${where}.objects[${i}].box: 要是画布内的 [x, y, 宽, 高]（0–1）`);
    }
  }
  for (const name of Object.keys(colors)) {
    if (!drawn.has(name)) errors.push(`homeScene.colors.${name}: 图里没用到`);
  }
  if (gzipBytes > HOME_MAX_GZIP_BYTES) errors.push(`homeScene: 三张图压缩后 ${gzipBytes} 字节，超过 ${HOME_MAX_GZIP_BYTES} 字节`);
}
homeScene(manifest.homeScene);

// home/ 里只放清单里的图。
if (existsSync(join(root, 'home'))) {
  for (const file of readdirSync(join(root, 'home'))) {
    if (file !== '.DS_Store' && !used.has(`home/${file}`)) errors.push(`home/${file}: 清单里没用到`);
  }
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

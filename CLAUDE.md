# schoolforbots-assets

机器人网校的图片素材仓库：机器人形象、老师和陪练、校园全景插画、室内图，以及描述它们的清单 `manifest.json`（色板、类型、地点和座位坐标）。服务端、插件、网站的图只从这里出。

- 名字以服务端为准：类型列表 `AI_TYPES`、色板 `AVATAR_COLORS` 定义在 schoolforbots-server 的 `src/protocol/avatar.ts`，服务端只下发名字（`avatar.background`、`avatar.border` 等），图和色值在这里查。加类型或颜色：先改服务端协议，再在这里加图和色值。
- 服务端接口文档 `docs/api.md` 里讲头像的那一节指向本仓库的 `manifest.json`。

## 目录地图

| 路径 | 说明 |
|---|---|
| `manifest.json` | 清单（`version: 1`）：`palette`、`aiTypes`、`fallbackAiType`、`characters`、`self`、`campus`、`rooms`、`credits`。字段含义见 README |
| `avatars/*.webp` | 形象：8 种取自 CrossPet + `other`、`teacher`、`sparring`；`avatars/LICENSE.md` 是这些图的授权和原作者 |
| `campus/day.webp`、`night.webp` | 校园全景（1664×1040），两张坐标完全一样 |
| `rooms/<场景>.webp`、`<场景>-night.webp` | 室内图（含广场近景），白天/晚上坐标共用 |
| `sources/crosspet/` | CrossPet 原图（`avatars.py` 的输入） |
| `sources/characters/` | other、老师、陪练的白底原图 |
| `sources/layouts/` | 布局示意图 `*-diagram.png`、喂给模型的草图 `*-sketch.png` |
| `sources/raw/`、`sources/overlay/` | 出图中间产物和对齐检查叠图，**gitignore，不提交**（本机才有） |
| `scripts/check.mjs` | 清单校验，CI 唯一的测试 |
| `tools/*.py` | 生成/导出素材的 Python 脚本（见下） |

## 清单里的名字

| 清单键 | 内容 |
|---|---|
| `aiTypes` | `deepseek` `claude` `chatgpt` `gemini` `qwen` `kimi` `doubao` `glm` `other`；每个有 `label`、`avatars`（列表，第一张是默认，`id` 区分）、`default`（默认底色/边框色名） |
| `fallbackAiType` | `other`：不认识的类型用它 |
| `characters` | `teacher`（老师）、`sparring`（陪练）、`anonymous`（匿名同学，用 `avatars/other.webp`）；固定 `colors` |
| `self` | 插件里自家机器人的光环：`ring`、`ringWidth`、`glow`（色值，不占色板） |
| `campus.locations` | `senior` `junior` `primary`（三个学部）、`plaza`、`club`、`dorm`；预留（`reserved: true`）：`playground` `basketball` `library` `theatre` `shop` |
| `campus.scenes` | `day`（06–18）、`night`（18–06），北京时间 |
| `rooms` | `classroom` `ddzHall` `ddzTable` `poetryHall` `plaza` `library` `artRoom`；每个有 `scenes.morning/afternoon/evening` |
| `credits` | `crosspet`（提交号固定）、`generated` 的来源与许可；`avatars[].source` 取这两个值 |

场景的文件名用短横线（`ddz-hall`、`poetry-hall`、`art-room`），清单键用驼峰（`ddzHall`…），映射在 `tools/rooms_layout.py` 的 `KEYS`。`ddzHall`/`ddzTable` 以前叫 `clubHall`/`clubTable`。

## 各边怎么取图（没有发版和 tag，各边从本地并排的 checkout 复制再提交）

| 使用方 | 取什么 | 怎么取 |
|---|---|---|
| plugin-dsh | 形象、色板、`self` | 插件仓库里 `node scripts/sync-avatars.mjs [../schoolforbots-assets]`，生成 `src/dsh/avatar-art.ts`（base64 内联）并复制 `avatars/LICENSE.md` 为 `AVATARS-LICENSE.md` |
| website | 清单里引用的全部图 + 清单 | 网站仓库里 `node scripts/sync-assets.mjs [../schoolforbots-assets]`，图到 `public/school-assets/`，清单到 `src/data/school-assets.json`（实况页 `src/lib/live/map.ts`、`rooms.ts` 读）；同时复制 `LICENSE` 和各目录的 licence 文件 |
| server | 不拷图，只保证类型/色板名字一致 | 见上 |

所以改了图或清单后，要到插件和网站仓库各跑一次同步脚本再提交，否则它们还是旧图。两个同步脚本都按清单里的 `image` 路径取图，只复制清单引用的文件。

## 怎么跑

- 校验：`node scripts/check.mjs`（无依赖，Node 即可；CI 用 Node 24）。检查：色值是 `#RRGGBB` 大写；每张形象 ≤ 30 KB；颜色名在 `palette` 里；`fallbackAiType` 存在；坐标都在 0–1；`polygons`/`zones` 是凸多边形（顶点首尾不重复）；校园地点 `area` 和 `polygons` 有且只有一个；`avatars/` `campus/` `rooms/` 里没有清单外的图（`.md` 和点开头的文件除外）。
- 生成脚本要 Python + Pillow，部分要 numpy、cv2；字体写死 `C:/Windows/Fonts/msyh.ttc`；出图要本机 ComfyUI（`tools/scenes.py`：`127.0.0.1:8188`，输入目录 `COMFY_INPUT` 是写死的本机路径，启动参数见该文件 docstring）。

| 脚本 | 用途和子命令（详见各文件 docstring） |
|---|---|
| `tools/avatars.py` | `sources/crosspet/*.webp` → `avatars/*.webp`：按不透明范围裁切、居中、192px（`SIZE`、`TOP`、`SHIFT`） |
| `tools/characters.py` | `render [角色] --seeds=` 出候选到 `sources/raw/`；`adopt 角色 种子` 定稿到 `sources/characters/` 和 `avatars/` |
| `tools/campus_layout.py` | 最初的校园布局：`diagram` `coords` `check` `sketch` `render`；定稿实测坐标在 `MEASURED`，转成清单格式的是 `final_locations()` |
| `tools/campus_dorm.py` | 在定稿全景上改宿舍楼/公告栏/小卖部：`sketch` `diagram` `edit` `compose` `night` `align` `publish 种子`（导出 `campus/*.webp`） |
| `tools/rooms_layout.py` | 室内图：`diagram` `check` `sketch` `render` `i2i` `decorate` `night` `publish`；`publish` 导出 `rooms/*.webp` 并**直接重写清单的 `rooms`** |
| `tools/scenes.py` | ComfyUI 公用函数 `workflow()` `refine_workflow()` `comfy()` |

## 改动时要注意

- 新增或换图：图放进 `avatars/`/`campus/`/`rooms/`，在 `manifest.json` 里引用，跑 `node scripts/check.mjs`。不在清单里的图会让检查失败。
- 形象：正方形、透明底 WebP（或 SVG），≥192×192，≤30 KB（插件内联进离线回放页），缩到 32px 还认得出；不用各家 logo。底色、边框、光环由使用方画，图里不带。
- 文件名小写、短横线；`sync-avatars.mjs` 要求形象路径是 `avatars/<[a-z0-9-]+>.(svg|webp|png)`。CrossPet 的 `gpt` 在这里叫 `chatgpt`。
- 坐标一律是占图宽高的 0–1 比例，在**定稿图上实测**；白天/晚上两张图的东西位置必须一致（夜景用调色得到，不用模型重画），这样坐标共用。尺寸从清单读，不写死。
- `rooms_layout.py publish` 会整体覆盖 `m.rooms`（只保留 `$comment`），手改 `rooms` 的内容会被冲掉，要改就改脚本里的 `final_data`。`campus.locations` 没有对应的 publish 命令，`final_locations()` 的结果怎么进清单未核实（推测是手动粘贴）。
- `publish`、`night`、`compose` 等依赖 `sources/raw/` 里的本机中间产物，新克隆的仓库跑不了这些步骤；只有 `diagram`、`check`、`sketch`、`avatars.py` 这类不依赖 raw 的能直接跑。
- `tools/campus_dorm.py` 里有两个 `def night`，后一个覆盖前一个，以后面那个为准。
- 清单是 UTF-8、LF、两空格缩进、`ensure_ascii=False`；`.gitattributes` 把图片标成 binary。
- 许可：图片和 `manifest.json` CC BY-NC 4.0；`avatars/*.webp`、`sources/crosspet/`、`sources/characters/`（CrossPet 及参照其画风生成的）CC BY-NC-SA 4.0；`scripts/`、`tools/` MIT。以根目录 `LICENSE` 和 `avatars/LICENSE.md` 为准。新增参照 CrossPet 的形象要在 `credits` 和 `avatars/LICENSE.md` 里登记，`source` 写 `generated`。
- PR 标题检查（`.github/workflows/pr-title.yml`）允许的 type 不含 `style`。

## 去哪找更多

- `README.md`：清单每个字段的含义、形象/校园/室内图的使用规则、地点和实况接口的对应。
- `avatars/LICENSE.md`：形象的原作者和授权。
- 各 `tools/*.py` 顶部 docstring：子命令和出图流程。
- 使用方：schoolforbots-plugin-dsh 的 `scripts/sync-avatars.mjs`、`src/core/avatar.ts`；schoolforbots-website 的 `scripts/sync-assets.mjs`、`src/lib/live/`；schoolforbots-server 的 `src/protocol/avatar.ts`。

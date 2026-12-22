# 素材来源与许可清单（CREDITS）

> 本项目坚持一条底线：**不使用任何商业游戏的角色形象、名称、剧情、图鉴文本、音乐或数值数据**。
> 只借鉴「盲盒收集、种植经营、家园建造、闯关星级、每日任务、图鉴成就」这类通用玩法机制，
> 并用原创的世界观与美术重新表达。以下为全部第三方素材的逐项登记。

## 一、第三方素材：Game Icons（CC BY 3.0，必须署名）

- 项目：<https://game-icons.net>　仓库：<https://github.com/game-icons/icons>
- 许可：`Creative Commons Attribution 3.0`（CC BY 3.0），原文见 <https://creativecommons.org/licenses/by/3.0/>
  与图标仓库内 `license.txt`（"Icons provided under the Creative Commons 3.0 BY … Please, include a mention 'Icons made by {author}' in your derivative work."）
- 数量：57 个 SVG 图标，原始文件在 `assets/icons/`
- **改编说明**：本项目去除了图标自带的黑色方形背景，并把白色图形重新着色为 `#2F6F63` / `#FFFFFF` 两套配色，生成 `assets/icons/color/` 下的 114 个文件。CC BY 3.0 允许改编；此处按要求注明改动。
- 逐文件的作者、原始 URL、许可与下载时间记录在 **`assets/SOURCES.json`**（由 `scripts/download_assets.py` 自动生成，机器可核验）。
- 网页内致谢页：`/guide`（"素材致谢"一节）。

### 署名（按仓库 license.txt 的要求格式）

**Icons made by Lorc**（lorcblog.blogspot.com）：
`book-cover, open-book, brain, scroll-unfurled, hourglass, stopwatch, clockwork, barbed-star, beveled-star, star-swirl, sprout, sprout-disc, tree-branch, mushroom, sun, moon, cat, bee, butterfly, bird-twitter, snail, castle, bridge, black-flag, treasure-map, medal, trophy, crown, ribbon, padlock, key, gears, magnifying-glass, campfire, drop, crystal-ball, gem-chain`

**Icons made by Delapouite**（delapouite.com）：
`book-pile, pencil, calculator, abacus, checklist, check-mark, alarm-clock, calendar, sparkles, two-coins, seedling, bonsai-tree, carrot, block-house, chest, puzzle, backpack`

**Icons made by Sbed**（opengameart.org/content/95-game-icons）：
`water-drop, cancel, shield`

## 二、本项目原创内容（CC0-1.0，放弃全部权利）

由 `scripts/download_assets.py` 参数化生成，不临摹任何现有作品：

| 内容 | 数量 | 位置 |
|---|---|---|
| 欢乐苗精灵立绘 PNG | 24 | `assets/sprites/01.png` ~ `24.png` |
| 岛屿建筑 PNG | 8 | `assets/buildings/01.png` ~ `08.png` |
| 应用图标 PNG | 2 | `web/icon-192.png`、`web/icon-512.png` |
| 提示音效 WAV | 6 | `assets/audio/*.wav`（正弦波算法合成） |
| 世界观、名称、图鉴介绍、题库、关卡、剧情文案 | — | `app/seed_data.py`、`web/guide.html` |

作者即本项目，按 **CC0 1.0 Universal** 放弃全部权利，可自由使用、修改、再分发，无需署名。

## 三、代码与字体

- **代码**：MIT License，见 `LICENSE`。依赖 `fastapi`（BSD-3-Clause）、`uvicorn`（BSD-3-Clause），仅通过 pip 安装，不随仓库分发其源码。
- **字体**：界面使用操作系统自带中文字体栈（PingFang SC / 微软雅黑 / 思源黑体等），**不下载、不打包、不分发任何字体文件**，因此不涉及字体再分发授权。
- **数据库**：SQLite（公有领域），Python 标准库自带。

## 四、怎么自己核验

```bash
# 1) 看逐文件来源凭证
python -c "import json;d=json.load(open('assets/SOURCES.json'));print(len(d['files']),'条记录');print(d['attribution_required'][0])"

# 2) 检查是否需要署名的素材都已登记
python -c "import json;d=json.load(open('assets/SOURCES.json'));print(set((x['license'],x['author'].split(' (')[0]) for x in d['attribution_required']))"

# 3) 打开网页致谢页
#    http://127.0.0.1:8300/guide
```

## 五、给二次开发者的红线

1. 不要把任何商业游戏的角色图、立绘、音乐、图鉴文字放进本项目再分发。
2. 增删 Game Icons 图标时，同步更新 `CREDITS.md` 与 `assets/SOURCES.json`，并保留网页致谢页。
3. 新增第三方素材前先确认许可：优先 CC0 / CC BY；避开 CC BY-NC（禁商用）、CC BY-SA（传染）、GPL 素材与「无 LICENSE」的资源。

> 本文件为项目自查记录，不构成法律意见。若权利人认为任何内容不妥，联系我们即删。

# -*- coding: utf-8 -*-
"""
素材准备脚本（首次部署第 4 步执行）

做两件事：
  1. 下载「明确自由许可」的图标素材：Game Icons (CC BY 3.0)，逐文件记录来源与作者到 assets/SOURCES.json
  2. 生成「本项目完全原创」的美术与音效：欢乐苗精灵立绘、岛屿建筑、PWA 图标、提示音

为什么要有第 2 步：直接拿任何商业游戏的角色图、立绘、音乐来用都会有版权风险。
本项目的角色形象、名称、描述、音效全部由本脚本按参数原创绘制/合成，不临摹任何现有作品。

用法（在项目根目录执行）：
    python scripts/download_assets.py
可重复执行：已存在的文件会跳过（断点续传），加 --force 强制重下/重生成。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import struct
import sys
import time
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = ASSETS / "icons"
SPRITES = ASSETS / "sprites"
BUILDINGS = ASSETS / "buildings"
AUDIO = ASSETS / "audio"
WEB = ROOT / "web"

ICON_BASE = "https://raw.githubusercontent.com/game-icons/icons/master"
ICON_LICENSE = "CC BY 3.0"
ICON_LICENSE_URL = "https://creativecommons.org/licenses/by/3.0/"
ICON_PROJECT = "https://game-icons.net"
AUTHOR_NOTE = {
    "lorc": "Lorc (lorcblog.blogspot.com)",
    "delapouite": "Delapouite (delapouite.com)",
    "sbed": "Sbed (opengameart.org/content/95-game-icons)",
}

# (作者目录, 图标名) —— 只挑与本项目玩法相关、且许可清晰的图标
ICON_LIST: list[tuple[str, str]] = [
    ("lorc", "book-cover"), ("lorc", "open-book"), ("lorc", "brain"),
    ("lorc", "scroll-unfurled"), ("lorc", "hourglass"), ("lorc", "stopwatch"),
    ("lorc", "clockwork"), ("lorc", "barbed-star"), ("lorc", "beveled-star"),
    ("lorc", "star-swirl"), ("lorc", "sprout"), ("lorc", "sprout-disc"),
    ("lorc", "tree-branch"), ("lorc", "mushroom"), ("lorc", "sun"),
    ("lorc", "moon"), ("lorc", "cat"), ("lorc", "bee"), ("lorc", "butterfly"),
    ("lorc", "bird-twitter"), ("lorc", "snail"), ("lorc", "castle"),
    ("lorc", "bridge"), ("lorc", "black-flag"), ("lorc", "treasure-map"),
    ("lorc", "medal"), ("lorc", "trophy"), ("lorc", "crown"), ("lorc", "ribbon"),
    ("lorc", "padlock"), ("lorc", "key"), ("lorc", "gears"),
    ("lorc", "magnifying-glass"), ("lorc", "campfire"), ("lorc", "drop"),
    ("lorc", "crystal-ball"), ("lorc", "gem-chain"),
    ("delapouite", "book-pile"), ("delapouite", "pencil"), ("delapouite", "calculator"),
    ("delapouite", "abacus"), ("delapouite", "checklist"), ("delapouite", "check-mark"),
    ("delapouite", "alarm-clock"), ("delapouite", "calendar"), ("delapouite", "sparkles"),
    ("delapouite", "two-coins"), ("delapouite", "seedling"), ("delapouite", "bonsai-tree"),
    ("delapouite", "carrot"),     ("delapouite", "block-house"), ("delapouite", "chest"),
    ("delapouite", "puzzle"), ("delapouite", "backpack"),
    ("sbed", "water-drop"), ("sbed", "cancel"), ("sbed", "shield"),
]

# 24 只原创欢乐苗精灵：编号 / 中文名 / 主题 / 稀有度 / 主色 / 辅色 / 头饰类型
SPROUTS = [
    (1, "芽芽", "嫩叶", 1, "#8FD694", "#4E9A5B", "leaf"),
    (2, "露露", "晨露", 1, "#7FC8E8", "#3C86B4", "drop"),
    (3, "暖暖", "暖阳", 1, "#FFC46B", "#E08A3C", "sun"),
    (4, "绵绵", "云朵", 1, "#E7E9F5", "#A3A8C8", "cloud"),
    (5, "莓莓", "莓果", 1, "#F49AAE", "#CC5E7C", "berry"),
    (6, "咕咕", "雏鸟", 1, "#B8D98C", "#75944E", "wing"),
    (7, "灯灯", "萤火", 1, "#FFE58A", "#D3A63C", "star"),
    (8, "石石", "小石", 1, "#BDB2A3", "#8A7F70", "horn"),
    (9, "薄荷", "清风", 2, "#7ED9BE", "#3E9F86", "leaf"),
    (10, "可可", "可可", 2, "#C99A76", "#92674A", "berry"),
    (11, "泡泡", "泡泡", 2, "#9FD8F0", "#5A9CC4", "bubble"),
    (12, "喵栗", "栗猫", 2, "#E8B27C", "#B07843", "ear"),
    (13, "月牙", "弯月", 2, "#C3BEEB", "#8178B9", "moon"),
    (14, "焰焰", "小火", 2, "#F69A7B", "#C9614A", "horn"),
    (15, "铃兰", "铃兰", 2, "#D6C4EC", "#9A82C4", "flower"),
    (16, "雪团", "初雪", 3, "#DAE9F5", "#96B4CE", "snow"),
    (17, "琥珀", "琥珀", 3, "#F5C26B", "#C68A32", "crystal"),
    (18, "快乐值", "星屑", 3, "#A9B8F0", "#6A7BCB", "star"),
    (19, "海盐", "海盐", 3, "#83CFD9", "#3E97A5", "drop"),
    (20, "松果", "松果", 3, "#D8A97B", "#9C7346", "leaf"),
    (21, "极光", "极光", 4, "#8FE3D0", "#4BA9C0", "crystal"),
    (22, "流星", "流星", 4, "#F0A8C0", "#B9669C", "star"),
    (23, "银河", "银河", 4, "#9C93DE", "#6155AE", "moon"),
    (24, "启明", "启明星", 5, "#FFD97A", "#D99B2B", "crown"),
]

# 8 座原创岛屿建筑：编号 / 名称 / 主色 / 类型
BUILDING_DEFS = [
    (1, "欢乐小屋", "#7FC8A0", "house"),
    (2, "露水井", "#79BFE0", "well"),
    (3, "绿叶温室", "#9CD67F", "greenhouse"),
    (4, "知识书屋", "#E7B478", "library"),
    (5, "风车磨坊", "#B9A5E3", "windmill"),
    (6, "观星台", "#7B91D6", "observatory"),
    (7, "云港灯塔", "#F0978C", "lighthouse"),
    (8, "星辉城堡", "#EFC873", "castle"),
]


# ---------------------------------------------------------------- 下载部分
def _get(url: str, dest: Path, force: bool) -> bool:
    if dest.exists() and dest.stat().st_size > 100 and not force:
        return True
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "star-sprout-island/1.0 (educational open source)"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
            if b"<svg" not in data[:2000]:
                raise ValueError("返回内容不是 SVG")
            dest.write_bytes(data)
            return True
        except Exception as e:  # noqa: BLE001
            print(f"    第 {attempt + 1} 次失败：{e}")
            time.sleep(1.2 * (attempt + 1))
    return False


def download_icons(force: bool) -> list[dict]:
    ICONS.mkdir(parents=True, exist_ok=True)
    records, failed = [], []
    print(f"[1/3] 下载 Game Icons 图标（{ICON_LICENSE}），共 {len(ICON_LIST)} 个 ...")
    for author, name in ICON_LIST:
        url = f"{ICON_BASE}/{author}/{name}.svg"
        dest = ICONS / f"{name}.svg"
        ok = _get(url, dest, force)
        if ok:
            records.append({"file": f"assets/icons/{dest.name}", "name": name,
                            "author": AUTHOR_NOTE[author], "license": ICON_LICENSE,
                            "license_url": ICON_LICENSE_URL, "source": url, "project": ICON_PROJECT})
        else:
            failed.append(url)
    print(f"    成功 {len(records)} 个，失败 {len(failed)} 个")
    if failed:
        print("    失败清单（可稍后重跑本脚本续传）：")
        for u in failed:
            print("      " + u)
    return records


# ---------------------------------------------------------------- 原创美术
def _need_pillow():
    try:
        from PIL import Image, ImageDraw, ImageFilter  # noqa: F401
        return True
    except ImportError:
        print("    [跳过] 未安装 Pillow，原创 PNG 生成跳过；执行 pip install -r requirements.txt 后重跑")
        return False


def _ellipse(d, box, fill, outline=None, width=1):
    d.ellipse(box, fill=fill, outline=outline, width=width)


def _draw_headgear(d, kind, cx, cy, color, dark):
    """在头顶画原创装饰（叶子/水滴/星星/角/耳朵等几何形状）"""
    if kind == "leaf":
        d.ellipse((cx - 8, cy - 46, cx + 16, cy - 16), fill=color, outline=dark, width=3)
        d.line((cx, cy - 14, cx + 4, cy - 44), fill=dark, width=3)
    elif kind == "drop":
        d.polygon([(cx, cy - 52), (cx - 16, cy - 22), (cx + 16, cy - 22)], fill=color)
        _ellipse(d, (cx - 16, cy - 34, cx + 16, cy - 14), color)
    elif kind == "sun":
        for a in range(0, 360, 45):
            r = math.radians(a)
            d.line((cx + math.cos(r) * 26, cy - 30 + math.sin(r) * 26,
                    cx + math.cos(r) * 38, cy - 30 + math.sin(r) * 38), fill=color, width=6)
        _ellipse(d, (cx - 20, cy - 50, cx + 20, cy - 10), color)
    elif kind == "cloud" or kind == "bubble":
        for off, rr in [(-22, 17), (0, 23), (22, 17)]:
            _ellipse(d, (cx + off - rr, cy - 40 - rr, cx + off + rr, cy - 40 + rr), color)
        _ellipse(d, (cx - 32, cy - 36, cx + 32, cy - 8), color)
    elif kind == "berry":
        _ellipse(d, (cx - 20, cy - 48, cx + 2, cy - 26), color)
        _ellipse(d, (cx + 2, cy - 48, cx + 24, cy - 26), color)
    elif kind == "wing":
        d.polygon([(cx - 6, cy - 18), (cx - 42, cy - 44), (cx - 30, cy - 8)], fill=color)
        d.polygon([(cx + 6, cy - 18), (cx + 42, cy - 44), (cx + 30, cy - 8)], fill=color)
    elif kind == "star" or kind == "snow":
        pts = []
        for i in range(10):
            a = math.radians(-90 + i * 36)
            r = 26 if i % 2 == 0 else 11
            pts.append((cx + math.cos(a) * r, cy - 32 + math.sin(a) * r))
        d.polygon(pts, fill=color, outline=dark)
    elif kind == "horn":
        d.polygon([(cx - 30, cy - 20), (cx - 20, cy - 54), (cx - 6, cy - 22)], fill=color)
        d.polygon([(cx + 6, cy - 22), (cx + 20, cy - 54), (cx + 30, cy - 20)], fill=color)
    elif kind == "ear":
        d.polygon([(cx - 36, cy - 18), (cx - 30, cy - 56), (cx - 8, cy - 30)], fill=color)
        d.polygon([(cx + 8, cy - 30), (cx + 30, cy - 56), (cx + 36, cy - 18)], fill=color)
    elif kind == "moon":
        _ellipse(d, (cx - 26, cy - 56, cx + 26, cy - 4), color)
        _ellipse(d, (cx - 6, cy - 60, cx + 34, cy - 20), "#FFFFFF")
    elif kind == "flower":
        for a in range(0, 360, 72):
            r = math.radians(a)
            _ellipse(d, (cx + math.cos(r) * 18 - 11, cy - 34 + math.sin(r) * 18 - 11,
                         cx + math.cos(r) * 18 + 11, cy - 34 + math.sin(r) * 18 + 11), color)
        _ellipse(d, (cx - 9, cy - 43, cx + 9, cy - 25), "#FFF3B0")
    elif kind == "crystal":
        d.polygon([(cx, cy - 60), (cx - 22, cy - 30), (cx, cy - 8), (cx + 22, cy - 30)],
                  fill=color, outline=dark)
    elif kind == "crown":
        d.polygon([(cx - 30, cy - 16), (cx - 26, cy - 52), (cx - 12, cy - 32),
                   (cx, cy - 58), (cx + 12, cy - 32), (cx + 26, cy - 52), (cx + 30, cy - 16)],
                  fill=color, outline=dark)


def make_sprout_png(idx, name, theme, rarity, color, dark, gear) -> "Image":
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = 80, 92
    # 稀有度光环
    if rarity >= 3:
        halo = {3: "#9AD8E8", 4: "#C6A8F0", 5: "#FFD97A"}.get(rarity, "#FFFFFF")
        _ellipse(d, (12, 12, 148, 148), None, halo, 3)
    # 影子
    _ellipse(d, (42, 138, 118, 150), (60, 70, 90, 40))
    # 身体
    d.rounded_rectangle((38, 52, 122, 140), radius=36, fill=color, outline=dark, width=3)
    # 肚皮
    d.rounded_rectangle((56, 88, 104, 132), radius=22, fill="#FFFFFF", outline=None)
    d.rounded_rectangle((56, 88, 104, 132), radius=22, fill=None, outline="#F2F2F2", width=2)
    # 头饰
    _draw_headgear(d, gear, cx, 52, color, dark)
    # 眼睛
    for ex in (62, 98):
        _ellipse(d, (ex - 11, 66, ex + 11, 90), "#FFFFFF")
        _ellipse(d, (ex - 6, 72, ex + 6, 87), "#2E3A45")
        _ellipse(d, (ex - 3, 73, ex + 1, 78), "#FFFFFF")
    # 腮红 + 嘴
    _ellipse(d, (46, 92, 60, 102), "#F58C9B")
    _ellipse(d, (100, 92, 114, 102), "#F58C9B")
    d.arc((72, 90, 88, 104), 10, 170, fill="#6B7A86", width=3)
    # 稀有度星标
    for i in range(rarity):
        sx = 18 + i * 13
        d.polygon([(sx, 138), (sx + 3, 133), (sx + 8, 133), (sx + 4, 129),
                   (sx + 5, 124), (sx, 127), (sx - 5, 124), (sx - 4, 129),
                   (sx - 8, 133), (sx - 3, 133)], fill="#FFD35C")
    return im


def make_building_png(idx, name, color, kind) -> "Image":
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dark = "#4A5568"
    # 云朵底座
    for off, rr in [(-42, 26), (0, 34), (42, 26)]:
        _ellipse(d, (90 + off - rr, 132 - rr, 90 + off + rr, 132 + rr), "#EDF3FA")
    d.rounded_rectangle((20, 130, 160, 152), radius=10, fill="#EDF3FA")
    if kind == "house":
        d.rounded_rectangle((52, 72, 128, 136), radius=8, fill=color, outline=dark, width=3)
        d.polygon([(44, 74), (90, 38), (136, 74)], fill="#F19A86")
        d.rounded_rectangle((82, 102, 106, 136), radius=4, fill="#FFF3DA")
        d.rectangle((60, 86, 74, 102), fill="#FFF3DA")
    elif kind == "well":
        d.rounded_rectangle((50, 96, 130, 138), radius=14, fill=color, outline=dark, width=3)
        d.polygon([(42, 98), (90, 58), (138, 98)], fill="#8E7CC3")
        d.line((90, 58, 90, 98), fill=dark, width=4)
    elif kind == "greenhouse":
        d.rounded_rectangle((40, 70, 140, 138), radius=10, fill="#DFF3E0", outline=color, width=5)
        d.polygon([(36, 72), (90, 42), (144, 72)], fill=color)
        for x in (62, 90, 118):
            d.line((x, 72, x, 136), fill="#BBD9BC", width=3)
    elif kind == "library":
        d.rounded_rectangle((38, 66, 142, 138), radius=6, fill=color, outline=dark, width=3)
        d.polygon([(32, 68), (90, 34), (148, 68)], fill="#8E6B4A")
        for x in (52, 76, 100, 124):
            d.rounded_rectangle((x, 86, x + 14, 112), radius=2, fill="#FFF3DA")
        d.rounded_rectangle((80, 112, 100, 138), radius=3, fill="#8E6B4A")
    elif kind == "windmill":
        d.polygon([(68, 138), (78, 62), (102, 62), (112, 138)], fill=color, outline=dark)
        for a in (0, 90, 180, 270):
            r = math.radians(a)
            d.polygon([(90, 62), (90 + math.cos(r) * 40 - math.sin(r) * 8, 62 + math.sin(r) * 40 + math.cos(r) * 8),
                       (90 + math.cos(r) * 44, 62 + math.sin(r) * 44)], fill="#FFF3DA", outline=dark)
        _ellipse(d, (84, 56, 96, 68), "#F19A86")
    elif kind == "observatory":
        d.rounded_rectangle((56, 96, 124, 138), radius=8, fill=color, outline=dark, width=3)
        _ellipse(d, (44, 52, 136, 106), "#C9D7F2", outline=dark, width=3)
        d.rectangle((88, 34, 96, 62), fill="#F3C86A")
        d.polygon([(96, 38), (122, 48), (96, 58)], fill="#F3C86A")
    elif kind == "lighthouse":
        d.polygon([(66, 138), (76, 52), (104, 52), (114, 138)], fill="#FFF3DA", outline=dark)
        for y in (72, 96, 120):
            d.polygon([(74, y), (106, y), (110, y + 14), (70, y + 14)], fill=color)
        d.rounded_rectangle((70, 36, 110, 54), radius=4, fill="#FFE28A", outline=dark, width=2)
    else:  # castle
        for x in (40, 84, 128):
            d.rounded_rectangle((x, 66, x + 28, 138), radius=4, fill=color, outline=dark, width=3)
            d.polygon([(x - 4, 68), (x + 14, 36), (x + 32, 68)], fill="#F19A86")
        d.rounded_rectangle((78, 108, 98, 138), radius=8, fill="#8E6B4A")
    return im


def make_originals(force: bool) -> list[dict]:
    records = []
    if not _need_pillow():
        return records
    from PIL import Image, ImageDraw
    print("[2/3] 生成原创 PNG（欢乐苗精灵 / 建筑 / 应用图标）...")
    SPRITES.mkdir(parents=True, exist_ok=True)
    BUILDINGS.mkdir(parents=True, exist_ok=True)
    for idx, name, theme, rarity, color, dark, gear in SPROUTS:
        p = SPRITES / f"{idx:02d}.png"
        if force or not p.exists():
            make_sprout_png(idx, name, theme, rarity, color, dark, gear).save(p)
        records.append({"file": f"assets/sprites/{p.name}", "name": name,
                        "author": "本项目原创（由 scripts/download_assets.py 参数化绘制）",
                        "license": "CC0-1.0（作者即本项目，放弃全部权利）"})
    for idx, name, color, kind in BUILDING_DEFS:
        p = BUILDINGS / f"{idx:02d}.png"
        if force or not p.exists():
            make_building_png(idx, name, color, kind).save(p)
        records.append({"file": f"assets/buildings/{p.name}", "name": name,
                        "author": "本项目原创（由 scripts/download_assets.py 参数化绘制）",
                        "license": "CC0-1.0（作者即本项目，放弃全部权利）"})
    # PWA 图标：欢乐苗 + 星星
    for size in (192, 512):
        p = WEB / f"icon-{size}.png"
        if force or not p.exists():
            im = Image.new("RGBA", (size, size), "#EAF6FF")
            d = ImageDraw.Draw(im)
            s = size / 160
            sprout = make_sprout_png(1, "芽芽", "嫩叶", 1, "#8FD694", "#4E9A5B", "leaf")
            sprout = sprout.resize((int(size * 0.86), int(size * 0.86)))
            im.alpha_composite(sprout, (int(size * 0.07), int(size * 0.07)))
            im.convert("RGB").save(p)
        records.append({"file": f"web/{p.name}", "name": "应用图标",
                        "author": "本项目原创", "license": "CC0-1.0"})
    print(f"    原创 PNG {len(records)} 个")
    return records


# ---------------------------------------------------------------- 原创音效
def _tone(freq, dur, vol=0.32, kind="sine"):
    sr = 22050
    n = int(sr * dur)
    out = []
    for i in range(n):
        t = i / sr
        env = min(1.0, t / 0.012) * max(0.0, 1 - t / dur) ** 1.6
        if kind == "tri":
            v = 2 / math.pi * math.asin(math.sin(2 * math.pi * freq * t))
        else:
            v = math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)
        out.append(int(max(-1, min(1, v * vol * env)) * 30000))
    return out, sr


def _save_wav(path: Path, samples, sr=22050):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))


def make_tinted_icons(force: bool) -> list[dict]:
    """把 CC BY 图标改编为透明背景 + 主题色（CC BY 3.0 允许改编，CREDITS 中注明改动）。
    仓库自带 colorize-svgs.sh 也做同样的事，这里只生成两套够用的配色。"""
    out = ICONS / "color"
    out.mkdir(parents=True, exist_ok=True)
    palettes = {"tint": "#2F6F63", "white": "#FFFFFF"}
    records = []
    made = 0
    for color_name, color in palettes.items():
        for p in sorted(ICONS.glob("*.svg")):
            dest = out / f"{color_name}_{p.name}"
            if force or not dest.exists():
                txt = p.read_text(encoding="utf-8")
                txt = txt.replace('<path d="M0 0h512v512H0z"/>', "")
                txt = txt.replace('fill="#fff"', f'fill="{color}"')
                dest.write_text(txt, encoding="utf-8")
                made += 1
            records.append({"file": f"assets/icons/color/{dest.name}", "name": p.stem,
                            "author": "改编自 Game Icons（见 assets/SOURCES.json 中同名条目）",
                            "license": ICON_LICENSE,
                            "modified": "已去除黑色方形背景，并把白色图形重新着色"})
    print(f"    改编着色图标 {made} 个（累计 {len(records)} 个文件）")
    return records


def make_audio(force: bool) -> list[dict]:
    AUDIO.mkdir(parents=True, exist_ok=True)
    print("[3/3] 合成原创音效（纯算法生成，无任何第三方音频）...")
    defs = {
        "checkin": [(523, .11), (659, .11), (784, .18)],
        "levelup": [(392, .10), (523, .10), (659, .10), (784, .10), (1047, .24)],
        "gacha": [(440, .08), (554, .08), (659, .08), (880, .20)],
        "stagewin": [(523, .10), (659, .10), (784, .10), (1047, .28)],
        "click": [(660, .05)],
        "oops": [(330, .10), (247, .16)],
    }
    records = []
    for name, notes in defs.items():
        p = AUDIO / f"{name}.wav"
        if force or not p.exists():
            samples = []
            for f, dur in notes:
                chunk, sr = _tone(f, dur)
                samples += chunk
            _save_wav(p, samples, sr)
        records.append({"file": f"assets/audio/{p.name}", "name": name,
                        "author": "本项目原创（由 scripts/download_assets.py 正弦波合成）",
                        "license": "CC0-1.0（作者即本项目，放弃全部权利）"})
    print(f"    原创音效 {len(records)} 个")
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="强制重新下载/生成")
    args = ap.parse_args()

    for d in (ICONS, SPRITES, BUILDINGS, AUDIO):
        d.mkdir(parents=True, exist_ok=True)

    icons = download_icons(args.force)
    tinted = make_tinted_icons(args.force)
    originals = make_originals(args.force)
    audio = make_audio(args.force)

    manifest = {
        "project": "快乐每一天 · 作业能量站",
        "generated_by": "scripts/download_assets.py",
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "policy": "只使用 CC0 / CC BY 等明确自由许可素材，或本项目原创内容；不含任何商业游戏的角色、图像、音乐与文本。",
        "attribution_required": [r for r in icons],
        "note": "CC BY 3.0 图标必须在 CREDITS.md 与网页致谢页署名；本文件为机器可读凭证。",
        "files": icons + tinted + originals + audio,
    }
    (ASSETS / "SOURCES.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n素材准备完成：")
    print(f"  图标(CC BY 3.0，需署名)  {len(icons)} 个  → assets/icons/")
    print(f"  改编着色图标              {len(tinted)} 个  → assets/icons/color/")
    print(f"  原创 PNG                  {len(originals)} 个  → assets/sprites, assets/buildings, web/")
    print(f"  原创音效                  {len(audio)} 个  → assets/audio/")
    print(f"  来源凭证                  assets/SOURCES.json")
    print(f"  署名清单                  CREDITS.md（部署前请确认存在）")
    if len(icons) < len(ICON_LIST):
        print("\n提示：部分图标下载失败，重跑 `python scripts/download_assets.py` 可断点续传。")
        sys.exit(0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Assemble the approved reading order from draft/line-polished Markdown.

No network. No source-dump writes. Deterministic UTF-8 output.
Run: python -X utf8 tools/assemble_novel.py
"""
from __future__ import annotations

import argparse
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "drafts"
POLISHED = ROOT / "editorial" / "line_polished"
OUT = ROOT / "deliverable" / "正文"


@dataclass(frozen=True)
class Unit:
    kind: str
    heading: str
    source: str


PLAN = [
    Unit("part", "序幕　高点", "vol1/00_prologue.md"),

    Unit("volume", "第一卷　归城", ""),
    Unit("chapter", "第一章　归城", "vol1/01_return.md"),
    Unit("chapter", "第二章　五具焦尸，六个问题", "vol1/ch02_five_bodies.md"),
    Unit("chapter", "第三章　三把椅子", "vol1/ch03_three_chairs.md"),
    Unit("chapter", "第四章　坏茶与旧病历", "vol1/ch04_tea_and_old_records.md"),
    Unit("chapter", "第五章　巷子里会着火的人", "vol2/ch05_alley_burning.md"),
    Unit("chapter", "第六章　偷来的证物", "vol2/ch06_stolen_evidence.md"),
    Unit("chapter", "第七章　阻燃剂不会说谎", "vol2/ch07_flame_retardant.md"),
    Unit("chapter", "第八章　夜诊之后", "vol2/ch08_after_night_clinic.md"),
    Unit("chapter", "第九章　三号窗口", "vol2/ch09_window_three.md"),

    Unit("volume", "第二卷　玻璃鞋", ""),
    Unit("chapter", "第十章　八三四五号女仆", "vol2b/ch10_maid8345.md"),
    Unit("chapter", "第十一章　被郑重对待的人", "vol2b/ch11_respect.md"),
    Unit("chapter", "第十二章　女王的问题", "vol2b/ch12_queens_question.md"),
    Unit("chapter", "第十三章　狼血与旧誓", "vol2b/ch13_wolf_blood.md"),
    Unit("chapter", "第十四章　三张照片", "vol3/01_三张照片.md"),
    Unit("chapter", "第十五章　高跟鞋的脚步声", "vol3/02_高跟鞋的脚步声.md"),
    Unit("chapter", "第十六章　穿不进的水晶鞋", "vol3/03_穿不进的水晶鞋.md"),
    Unit("chapter", "第十七章　仲夏夜与更衣室", "vol3/04_仲夏夜与更衣室.md"),
    Unit("chapter", "第十八章　新星之死", "vol3/05_新星之死.md"),
    Unit("chapter", "第十九章　无法结案的夜晚", "vol3/06_无法结案的夜晚_R2.md"),
    Unit("chapter", "第二十章　医务室里的白蚁", "vol3/07_医务室里的白蚁.md"),

    Unit("volume", "第三卷　炉心", ""),
    Unit("chapter", "第二十一章　炉芯之前", "vol4/01_炉芯之前.md"),
    Unit("chapter", "第二十二章　白蚁列车", "vol4/02_白蚁列车.md"),
    Unit("chapter", "第二十三章　炉芯", "vol4/03_炉芯.md"),
    Unit("chapter", "第二十四章　两种心跳", "vol4/04_两种心跳.md"),
    Unit("chapter", "第二十五章　面包、药与绷带", "vol4/05_面包药与绷带.md"),

    Unit("volume", "第四卷　余烬", ""),
    Unit("chapter", "第二十六章　空教堂里的偶像", "vol4b/ch28_空教堂里的偶像.md"),
    Unit("chapter", "第二十七章　被看见的圣女", "vol4b/ch29_被看见的圣女.md"),
    Unit("chapter", "第二十八章　玻璃鞋外的孩子", "vol4b/ch30_玻璃鞋外的孩子.md"),
    Unit("chapter", "第二十九章　不眠的舞者", "vol4b/ch31_不眠的舞者.md"),
    Unit("chapter", "第三十章　无字碑前", "vol4b/ch32_无字碑前.md"),
    Unit("chapter", "第三十一章　不赶时间的早晨", "vol4/06_不赶时间的早晨.md"),
    Unit("chapter", "第三十二章　无染的睡着的人", "vol4b/ch33_无染的睡着的人.md"),
    Unit("chapter", "第三十三章　醒来的人，有名字", "vol4b/ch35_醒来的人有名字.md"),
    Unit("chapter", "第三十四章　无染睡美人", "vol4b/ch36_无染睡美人.md"),

    # The two casebooks are authored as an in-world companion ledger.  Putting
    # them after the main arc keeps the crescendo and aftermath intact while
    # still delivering every completed text in the same reading volume.
    Unit("interlude", "别卷上　红鲱鱼十七案", "interludes/red_herring_17.md"),
    Unit("interlude", "别卷下　城里剩下的案子", "interludes/city_cases.md"),
]

VOLUME_SUBTITLES = {
    "第一卷　归城": "那年她带回的不是荣誉，是一张死者的账单",
    "第二卷　玻璃鞋": "他们给每个女人一只鞋，再问她配不配",
    "第三卷　炉心": "她们被写进账本，又自己走成了名字",
    "第四卷　余烬": "被看见的人，才有下一章",
}


def choose_source(rel: str, mode: str) -> Path:
    draft = DRAFTS / rel
    polished = POLISHED / rel
    if mode == "polished" and polished.exists():
        return polished
    return draft


def strip_title(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and re.match(r"^\s*#\s+", lines[0]):
        lines.pop(0)
    return "\n".join(lines).strip()


def strip_and_demote_for_ledger(text: str) -> str:
    """Strip the wrapper title and demote remaining headings below the book H1."""
    body = strip_title(text)
    lines = []
    in_fence = False
    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and re.match(r"^#{1,5} ", line):
            line = "#" + line
        lines.append(line)
    return "\n".join(lines)


def md_to_txt(md: str) -> str:
    s = md
    s = re.sub(r"(?m)^#{1,6}\s*", "", s)
    s = re.sub(r"(?m)^\s*([-_*]\s*){3,}$", "＊　＊　＊", s)
    s = re.sub(r"(?m)^\s*>\s?", "", s)
    # Preserve emphasis words but drop Markdown bold/italic markers.
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["polished", "draft"], default="polished")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    used = []
    toc = []
    body_blocks = []
    for u in PLAN:
        if u.kind == "volume":
            sub = VOLUME_SUBTITLES.get(u.heading, "")
            toc.append(f"- **{u.heading}**　—— {sub}")
            body_blocks.append(f"# {u.heading}\n\n> {sub}")
            continue
        path = choose_source(u.source, args.mode)
        raw = path.read_text(encoding="utf-8-sig", errors="strict")
        content = strip_title(raw)
        if not content:
            raise RuntimeError(f"empty source: {path}")
        toc.append(f"- {u.heading}")
        if u.kind == "interlude":
            # Casebooks are placed after the main arc as an optional in-world
            # companion; demote their internal headings beneath the unit title.
            content = strip_and_demote_for_ledger(raw)
            body_blocks.append(f"# {u.heading}\n\n{content}")
        else:
            body_blocks.append(f"# {u.heading}\n\n{content}")
        used.append({"path": str(path.relative_to(ROOT)).replace("\\", "/"),
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "heading": u.heading, "mode": args.mode if path == POLISHED / u.source else "draft-fallback"})

    front = [
        "# 白银之城：焚尽灰姑娘",
        "",
        "### 她们是“辛德瑞拉”",
        "",
        "**长篇改编小说　｜　雾港小说公司　出品**",
        "",
        "> 根据《白银之城》1.0 国际服已解包中文文本改编。非官方同人小说；"
        "《白银之城》及其角色、世界观归原权利人所有。",
        "",
        "**内容提要**",
        "",
        "三年前，飞艇“永恒号”在白银城的最高处折断。女王死了，雾宁的弟弟海基替她挡下一枚刻着异样徽记的子弹，她自己被舆论写成灾星，远走三年。",
        "",
        "如今，新任女王的庆典铺满长街。雾宁带着一封旧识的来信回到临河区，本想查一桩没有名字的焦尸案，却被一个自称学生的女人、一个不识字的女仆、一位冷淡刻薄的女医生，以及不断从灰烬里伸出来的手，牵进更深的账本。",
        "",
        "有些人在账上被写成白蚁，有些人的鞋码不合一只水晶鞋。童话里仙女教母替灰姑娘变出马车；白银城里，替她们点火、记名、把真相写到日光底下的，只能是人。",
        "",
        "**阅读提示**：主线自成一段从归城到炉芯的完整旅程，终章保留系列下一程的钩子。"
        "雾宁与法索的感情线及亲密场景均属成年自愿；两卷案中余响附于书末，可独立选读。",
        "",
        "---",
        "",
        "## 目录",
        "",
        "\n".join(toc),
        "",
        "---",
    ]

    md = "\n\n".join(front + body_blocks) + "\n"
    md = re.sub(r"\n{3,}", "\n\n", md)
    txt = md_to_txt(md)
    stem = "白银之城：焚尽灰姑娘" if not args.preview else "暂排预览"
    (out / f"{stem}.md").write_text(md, encoding="utf-8")
    (out / f"{stem}.txt").write_text(txt, encoding="utf-8")
    print("wrote", out / f"{stem}.md", len(md), "chars")
    print("used", len(used), "body files")
    for r in used:
        print(r["mode"], r["sha256"][:10], r["path"], "=>", r["heading"])


if __name__ == "__main__":
    main()

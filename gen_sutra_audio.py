#!/usr/bin/env python3
"""
Pre-synthesize natural human-like Mandarin TTS (.mp3) for all 6 sutras
in sutras/texts.json using edge-tts (zh-CN-YunxiNeural, rate=-15%) with
sentence/couplet/line-level synthesis + real silence pauses via ffmpeg.
"""
import asyncio
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
import edge_tts

ROOT = Path(__file__).resolve().parent
SUTRAS = ROOT / "sutras"
AUDIO_DIR = SUTRAS / "audio"
VOICE = "zh-CN-YunxiNeural"
RATE = "-15%"
CONC = 8
FORCE = "--force" in sys.argv

# Unambiguous Mandarin characters for all 209 mantra pinyin syllables
PINYIN_CHAR = {
    "biàn": "遍", "bàng": "棒", "bá": "拔", "bì": "必", "bí": "鼻", "bò": "播", "bó": "伯", "bù": "布",
    "bā": "八", "bēi": "悲", "bēng": "崩", "bīng": "冰", "bō": "波", "bǐ": "比", "bǔ": "补",
    "chà": "刹", "chàn": "忏", "chá": "茶", "cháng": "常", "chí": "持", "chú": "除", "chē": "车", "chēn": "嗔", "chū": "出",
    "cuì": "脆", "cì": "次",
    "diàn": "电", "dié": "叠", "diǎn": "点", "duò": "舵", "duō": "多", "dàn": "但", "dá": "达", "dì": "帝",
    "dòu": "豆", "dù": "度", "dùn": "顿", "dān": "丹", "dīng": "丁", "dū": "都", "dǐ": "底",
    "fàn": "梵", "fá": "伐", "fáng": "房", "fèi": "费", "fó": "佛",
    "gé": "格", "gǔ": "古",
    "hàn": "汉", "hé": "和", "hē": "喝", "hū": "呼", "hǔ": "虎",
    "jiàn": "见", "jié": "杰", "jiā": "加", "jiē": "接", "jiū": "究", "jué": "决", "jì": "记", "jí": "吉",
    "jù": "具", "jī": "基", "jǐn": "紧",
    "liàn": "练", "lián": "连", "luó": "罗", "là": "辣", "lài": "赖", "lán": "兰", "láng": "郎", "láo": "劳",
    "léng": "楞", "lì": "利", "lí": "离", "líng": "灵", "lù": "路", "lú": "卢", "lüè": "略", "lǐ": "礼",
    "me": "么", "miè": "灭", "miē": "咩", "miǎo": "秒", "màn": "曼", "máng": "忙", "méng": "蒙", "mì": "密",
    "mí": "弥", "mò": "末", "mó": "摩", "móu": "谋", "mù": "木", "mē": "么", "mǔ": "母",
    "nuò": "诺", "nuó": "挪", "nà": "那", "nàn": "难", "ná": "拿", "nán": "南", "ní": "尼", "níng": "宁",
    "nú": "奴", "nǐ": "你", "nǚ": "女",
    "piāo": "飘", "pàn": "判", "pán": "盘", "péng": "朋", "pí": "皮", "pín": "贫", "pó": "婆", "pú": "菩", "pō": "坡", "pǔ": "普",
    "qián": "前", "qié": "茄", "qiān": "千", "qí": "奇", "qī": "七", "qǐ": "起",
    "ruò": "若",
    "shuì": "睡", "shuò": "硕", "shàn": "善", "shè": "社", "shèng": "圣", "shé": "蛇", "shì": "世", "shí": "十",
    "shù": "树", "shā": "沙", "shān": "山", "shāng": "商", "shē": "奢", "shě": "舍", "shī": "师", "shū": "书", "shǐ": "始",
    "suō": "梭", "suǒ": "所", "sà": "萨", "sè": "色", "sì": "四", "sù": "素", "sā": "撒", "sān": "三", "sēng": "僧", "sī": "思", "sū": "苏",
    "tiáo": "条", "tuó": "陀", "tuō": "托", "tà": "踏", "tán": "坛", "tè": "特", "téng": "腾", "tí": "提",
    "tóu": "头", "tù": "兔", "tú": "图", "tā": "他",
    "wén": "文", "wā": "哇", "wū": "屋", "wǎng": "网",
    "xià": "下", "xiè": "谢", "xìn": "信", "xī": "西",
    "yào": "要", "yáng": "阳", "yè": "夜", "yé": "耶", "yì": "义", "yìn": "印", "yí": "宜", "yù": "玉",
    "yùn": "运", "yān": "烟", "yē": "耶", "yě": "也", "yī": "一", "yīn": "音", "yōng": "拥", "yǎn": "演", "yǐn": "引",
    "zhuì": "坠", "zhà": "炸", "zhàn": "站", "zhàng": "丈", "zhái": "宅", "zhé": "折", "zhì": "智", "zhí": "直",
    "zhù": "住", "zhān": "瞻", "zhē": "遮", "zhě": "者", "zhī": "知", "zhǐ": "止", "zhǔ": "主",
    "zuò": "作", "zài": "在", "ài": "爱", "áng": "昂", "òng": "瓮", "ā": "啊",
}

PROSE_FIXES = [
    ("南无", "拿摩"),
    ("阿弥陀", "啊弥陀"),
    ("阿耨多罗", "啊耨多罗"),
    ("阿逸多", "啊逸多"),
    ("阿鞞跋致", "啊鞞跋致"),
    ("阿閦鞞", "啊閦鞞"),
    ("阿罗汉", "啊罗汉"),
    ("阿修罗", "啊修罗"),
    ("阿僧祇", "啊僧祇"),
    ("阿提目多伽", "啊提目多茄"),
    ("阿㝹楼驮", "啊楼驮"),
    ("般若", "波惹"),
    ("摩诃", "摩喝"),
    ("迦叶", "迦社"),
    ("祇树", "其树"),
    ("给孤独", "己孤独"),
    ("极乐", "极乐"),
    ("作天乐", "作天月"),
    ("宝行树", "宝航树"),
    ("雨天曼陀罗华", "玉天曼陀罗华"),
    ("雨曼陀罗华", "玉曼陀罗华"),
    ("乐习苦行", "要习苦行"),
    ("衣裓", "衣格"),
    ("莎婆诃", "梭婆喝"),
    ("揭帝", "杰帝"),
    ("波罗揭帝", "波罗杰帝"),
    ("波罗僧揭帝", "波罗僧杰帝"),
    ("菩提", "菩提"),
    ("薝", "瞻"),
    ("精了", "精蓼"),
    ("觉了", "觉蓼"),
    ("味亡了无有", "味亡蓼无有"),
    ("湛了", "湛蓼"),
]

# Common Sanskrit prefix/phrase chunks in mantra transliterations for steady cadence
MANTRA_PREFIXES = (
    "拿摩", "撒达他", "婆茄婆帝", "三秒三菩陀", "菩提萨舵", "摩喝萨舵",
    "撒多南", "摩喝", "萨婆", "婆卢杰帝", "婆卢吉帝",
)


def fix_prose(text: str) -> str:
    for old, new in PROSE_FIXES:
        text = text.replace(old, new)
    return text


def split_prose_segments(text: str):
    """Split classical Buddhist prose into natural sentences with breath pauses."""
    text = fix_prose(text.strip())
    # Split after sentence-ending punctuation or colons; re-attach leading closing quotes
    raw_parts = re.split(r"(?<=[。！？；：])", text)
    segs = []
    for part in raw_parts:
        s = part.strip()
        if not s:
            continue
        m_q = re.match(r"^([」”』]+)(.*)$", s)
        if m_q and segs:
            prev_t, prev_p = segs[-1]
            segs[-1] = (prev_t + m_q.group(1), prev_p)
            s = m_q.group(2).strip()
            if not s:
                continue
        pause = 320 if s.endswith("：") else 550
        segs.append((s, pause))
    if segs:
        segs[-1] = (segs[-1][0], 0)
    return segs


def build_verse_segments(lines):
    """Synthesize Buddhist verse by couplet with steady pauses."""
    segs = []
    # If lines already contain couplet punctuation (e.g. wenshu 10-char lines), keep 1 line per utterance
    already_couplets = any(re.search(r"[，；。！？]", l) for l in lines)
    i = 0
    while i < len(lines):
        if already_couplets or i + 1 >= len(lines):
            pair = lines[i].strip()
            i += 1
        else:
            pair = lines[i].strip() + "，" + lines[i + 1].strip()
            i += 2
        t = fix_prose(pair)
        if not re.search(r"[。！？；]$", t):
            t = t.rstrip("，、") + "。"
        pause = 620 if re.search(r"[。！？]$", t) else 460
        segs.append((t, pause))
    if segs:
        segs[-1] = (segs[-1][0], 0)
    return segs


def pace_mantra_line(chars_str: str) -> str:
    """Insert gentle rhythmic commas inside very long mantra lines (>8 syllables)."""
    if len(chars_str) <= 8:
        return chars_str + "。"
    out = []
    rem = chars_str
    while len(rem) > 7:
        matched = False
        for pref in MANTRA_PREFIXES:
            if rem.startswith(pref) and len(rem) - len(pref) >= 3:
                out.append(pref)
                rem = rem[len(pref):]
                matched = True
                break
        if not matched:
            cut = 4 if len(rem) >= 8 else 3
            out.append(rem[:cut])
            rem = rem[cut:]
    if rem:
        out.append(rem)
    return "，".join(out) + "。"


def build_mantra_segments(lines):
    """Synthesize each mantra sentence individually with breath pauses (extra at every 8th line)."""
    segs = []
    for l in lines:
        chars = []
        for p in l["pinyin"]:
            assert p in PINYIN_CHAR, f"Missing pinyin mapping: {p}"
            chars.append(PINYIN_CHAR[p])
        tts = pace_mantra_line("".join(chars))
        pause = 680 if (l["n"] % 8 == 0) else 420
        segs.append((tts, pause))
    if segs:
        segs[-1] = (segs[-1][0], 0)
    return segs


def build_tracks():
    data = json.loads((SUTRAS / "texts.json").read_text("utf-8"))
    manifest = {}
    jobs = []

    for b in data["books"]:
        bid = b["id"]
        tracks = []
        if bid in ("yaowang", "amituo", "xinjing"):
            blocks = [blk.copy() for blk in b["blocks"]]
            # Match app.js readingBlocks() merge of first short "如是我闻："
            if len(blocks) > 1 and blocks[0]["kind"] == "prose" and len(blocks[0]["text"]) < 12 and blocks[1]["kind"] == "prose":
                blocks[1]["text"] = blocks[0]["text"] + blocks[1]["text"]
                blocks.pop(0)
            for idx, blk in enumerate(blocks):
                if blk["kind"] == "prose":
                    segs = split_prose_segments(blk["text"])
                else:
                    segs = build_verse_segments(blk["lines"])
                fn = f"{bid}-{idx:02d}.mp3"
                tracks.append({
                    "file": fn,
                    "kind": "block",
                    "startId": f"sutra-block-{idx}",
                    "endId": f"sutra-block-{idx}",
                    "label": f"第{idx+1}/{len(blocks)}段",
                })
                jobs.append((segs, fn))
        elif bid == "wenshu":
            lines = b["blocks"][0]["lines"]
            step = 12
            chunks = [lines[i:i+step] for i in range(0, len(lines), step)]
            for idx, ch in enumerate(chunks):
                segs = build_verse_segments(ch)
                fn = f"{bid}-{idx:02d}.mp3"
                s_idx = idx * step
                e_idx = s_idx + len(ch) - 1
                tracks.append({
                    "file": fn,
                    "kind": "verse-range",
                    "startIdx": s_idx,
                    "endIdx": e_idx,
                    "label": f"第{s_idx+1}—{e_idx+1}行",
                })
                jobs.append((segs, fn))
        elif bid in ("dabei", "lengyan"):
            all_tracks = []
            idx_counter = 0
            for s_i, sec in enumerate(b["sections"]):
                lines = sec["lines"]
                step = 14 if bid == "dabei" else 18
                for start in range(0, len(lines), step):
                    ch = lines[start:start+step]
                    segs = build_mantra_segments(ch)
                    fn = f"{bid}-{idx_counter:02d}.mp3"
                    s_n = ch[0]["n"]
                    e_n = ch[-1]["n"]
                    lbl = f"{sec['title']} 第{s_n}—{e_n}句" if len(b["sections"]) > 1 else f"第{s_n}—{e_n}句"
                    all_tracks.append({
                        "file": fn,
                        "kind": "mantra-range",
                        "startLine": s_n,
                        "endLine": e_n,
                        "label": lbl,
                    })
                    jobs.append((segs, fn))
                    idx_counter += 1
            tracks = all_tracks
        manifest[bid] = tracks
    return manifest, jobs


def make_silence(tmp_dir: Path, ms: int) -> Path:
    p = tmp_dir / f"sil_{ms}.mp3"
    if not p.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                "-t", f"{ms / 1000:.3f}",
                "-c:a", "libmp3lame", "-b:a", "48k",
                str(p),
            ],
            check=True,
        )
    return p


async def synth_all(jobs):
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    todo = [
        (segs, fn)
        for (segs, fn) in jobs
        if FORCE or not (AUDIO_DIR / fn).exists() or (AUDIO_DIR / fn).stat().st_size == 0
    ]
    print(f"Voice={VOICE} Rate={RATE} | Total={len(jobs)} | Todo={len(todo)}")
    if not todo:
        return

    sem = asyncio.Semaphore(CONC)
    fails = []

    with tempfile.TemporaryDirectory(prefix="yangong_sutras_tts_") as tmp:
        tmp_dir = Path(tmp)
        sil_cache = {}
        for segs, _ in todo:
            for _, ms in segs:
                if ms > 0 and ms not in sil_cache:
                    sil_cache[ms] = make_silence(tmp_dir, ms)

        async def synth_utterance(text: str, out_mp3: Path):
            async with sem:
                for attempt in range(4):
                    try:
                        comm = edge_tts.Communicate(text, VOICE, rate=RATE)
                        await comm.save(str(out_mp3))
                        if out_mp3.exists() and out_mp3.stat().st_size > 200:
                            return True
                    except Exception as e:
                        if attempt == 3:
                            raise RuntimeError(f"TTS failed for {text[:24]}: {e}")
                    await asyncio.sleep(1.2 * (attempt + 1))
            return False

        # Deduplicate identical utterances (big speedup on repeated mantra lines!)
        utt_map = {}
        for segs, _ in todo:
            for text, _ in segs:
                h = hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
                if h not in utt_map:
                    utt_map[h] = (text, tmp_dir / f"u_{h}.mp3")

        print(f"Synthesizing {len(utt_map)} unique natural segments...")
        done_u = 0

        async def run_u(h, text, path):
            nonlocal done_u
            try:
                await synth_utterance(text, path)
                done_u += 1
                if done_u % 50 == 0 or done_u == len(utt_map):
                    print(f"  segments {done_u}/{len(utt_map)}")
            except Exception as e:
                fails.append((h, str(e)))

        await asyncio.gather(*(run_u(h, t, p) for h, (t, p) in utt_map.items()))
        if fails:
            raise RuntimeError(f"Failed {len(fails)} segments: {fails[:5]}")

        for ti, (segs, fn) in enumerate(todo):
            list_file = tmp_dir / f"list_{ti}.txt"
            lines = []
            for text, pause_ms in segs:
                h = hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
                lines.append(f"file '{utt_map[h][1]}'")
                if pause_ms > 0:
                    lines.append(f"file '{sil_cache[pause_ms]}'")
            list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            out = AUDIO_DIR / fn
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "48k",
                    str(out),
                ],
                check=True,
            )
            if (ti + 1) % 20 == 0 or ti + 1 == len(todo):
                print(f"  assembled {ti+1}/{len(todo)} ({fn})")


def main():
    manifest, jobs = build_tracks()
    asyncio.run(synth_all(jobs))
    out_js = SUTRAS / "audio-manifest.js"
    out_js.write_text(
        "/* Generated by gen_sutra_audio.py */\nwindow.YANGONG_SUTRA_AUDIO="
        + json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    total_kb = sum((AUDIO_DIR / fn).stat().st_size for _, fn in jobs) / 1024
    print(f"Manifest written: {out_js.name} | {len(jobs)} mp3s | {total_kb/1024:.2f} MB")


if __name__ == "__main__":
    main()

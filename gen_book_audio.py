#!/usr/bin/env python3
"""
Pre-synthesize natural human-like Mandarin TTS (.mp3) for the 5 Fengshui books
in index.html (RAW) using edge-tts (zh-CN-YunxiNeural, rate=-14%) with
sentence-level synthesis + real silence pauses via ffmpeg for natural phrasing.
Outputs books/audio/*.mp3 and books/audio-manifest.js.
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
BOOKS_DIR = ROOT / "books"
AUDIO_DIR = BOOKS_DIR / "audio"
VOICE = "zh-CN-YunxiNeural"
RATE = "-14%"
CONC = 8
FORCE = "--force" in sys.argv


def extract_raw():
    node_code = r"""
const fs=require('fs'),vm=require('vm');
const html=fs.readFileSync(process.argv[1],'utf8');
const m=html.match(/const RAW = \{[\s\S]*?\n\};/);
const ctx={};
vm.runInNewContext(m[0].replace(/^const /,'var '),ctx);
process.stdout.write(JSON.stringify(ctx.RAW));
"""
    out = subprocess.check_output(["node", "-e", node_code, str(ROOT / "index.html")], text=True)
    return json.loads(out)


def fix_fengshui_tts(text: str) -> str:
    # Subtle pronunciation hints for classical Fengshui terms
    for old, new in [
        ("朝山", "潮山"),
        ("朝水", "潮水"),
        ("朝迎", "潮迎"),
        ("相朝", "相潮"),
        ("朝拜", "潮拜"),
        ("干山", "乾山"),
        ("干水", "乾水"),
        ("重重", "崇崇"),
    ]:
        text = text.replace(old, new)
    return text


def split_sentences(para: str):
    parts = [p.strip() for p in re.split(r"(?<=[。！？；])", para.strip()) if p.strip()]
    return parts if parts else [para.strip()]


def build_segments(book, ch):
    """Return list of (tts_text, pause_ms_after) for natural recitation phrasing."""
    segs = []
    is_batiao = book.get("type") == "batiao"
    for p_i, (_, p) in enumerate(ch):
        p = p.strip()
        if not p:
            continue
        is_song_hdr = is_batiao and bool(re.match(r"^第[一二三四五六七八]歌", p))
        is_sec_hdr = is_batiao and not is_song_hdr and len(p) <= 15 and not re.search(r"[，。；！？]", p)
        if is_song_hdr:
            t = re.sub(r"\s+", "，", p).rstrip("，。") + "。"
            segs.append((fix_fengshui_tts(t), 850))
        elif is_sec_hdr:
            segs.append((fix_fengshui_tts(p.rstrip("，。") + "。"), 680))
        else:
            sents = split_sentences(p)
            for s_i, s in enumerate(sents):
                t = fix_fengshui_tts(s)
                if not re.search(r"[。！？；]$", t):
                    t = t.rstrip("，、") + "。"
                is_last_sent_of_para = (s_i == len(sents) - 1)
                pause = 600 if is_last_sent_of_para else 450
                segs.append((t, pause))
    if segs:
        segs[-1] = (segs[-1][0], 0)
    return segs


def build_tracks():
    raw = extract_raw()
    manifest = {}
    jobs = []
    for key, book in raw.items():
        paras = book["paras"]
        tracks = []
        chunks = []
        cur = []
        cur_len = 0
        for idx, p in enumerate(paras):
            is_hdr = book.get("type") == "batiao" and p.startswith("第") and "歌" in p[:5]
            if cur and (is_hdr or cur_len + len(p) > 160):
                chunks.append(cur)
                cur = []
                cur_len = 0
            cur.append((idx, p))
            cur_len += len(p)
        if cur:
            chunks.append(cur)

        for ci, ch in enumerate(chunks):
            s_idx = ch[0][0]
            e_idx = ch[-1][0]
            segs = build_segments(book, ch)
            fn = f"{key}-{ci:02d}.mp3"
            tracks.append({
                "file": fn,
                "startIdx": s_idx,
                "endIdx": e_idx,
                "label": f"第{ci+1}/{len(chunks)}节",
            })
            jobs.append((segs, fn))
        manifest[key] = tracks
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

    with tempfile.TemporaryDirectory(prefix="yangong_books_tts_") as tmp:
        tmp_dir = Path(tmp)
        sil_cache = {}
        for ms in (450, 600, 680, 850):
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

        # Collect unique utterances across all todo tracks
        utt_map = {}
        for segs, _ in todo:
            for text, _ in segs:
                h = hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
                if h not in utt_map:
                    utt_map[h] = (text, tmp_dir / f"u_{h}.mp3")

        print(f"Synthesizing {len(utt_map)} natural sentences...")
        done_u = 0

        async def run_u(h, text, path):
            nonlocal done_u
            try:
                await synth_utterance(text, path)
                done_u += 1
                if done_u % 40 == 0 or done_u == len(utt_map):
                    print(f"  sentences {done_u}/{len(utt_map)}")
            except Exception as e:
                fails.append((h, str(e)))

        await asyncio.gather(*(run_u(h, t, p) for h, (t, p) in utt_map.items()))
        if fails:
            raise RuntimeError(f"Failed {len(fails)} utterances: {fails[:5]}")

        # Concatenate each track with exact silence pauses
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
            if (ti + 1) % 15 == 0 or ti + 1 == len(todo):
                print(f"  assembled {ti+1}/{len(todo)} ({fn})")


def main():
    manifest, jobs = build_tracks()
    asyncio.run(synth_all(jobs))
    out_js = BOOKS_DIR / "audio-manifest.js"
    out_js.write_text(
        "/* Generated by gen_book_audio.py */\nwindow.YANGONG_BOOK_AUDIO="
        + json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    total_kb = sum((AUDIO_DIR / fn).stat().st_size for _, fn in jobs) / 1024
    print(f"Manifest written: {out_js.name} | {len(jobs)} mp3s | {total_kb/1024:.2f} MB")


if __name__ == "__main__":
    main()

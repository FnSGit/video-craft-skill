#!/usr/bin/env python3
"""配音「整句回填」——terminal 后端专用：按录制结果重合成配音，帧号一字不动。

为什么 terminal 后端必须有这个脚本：
  先跑 core/tts_build.py 得到逐句帧区间（来自解说词语速），再写分镜把
  cast 片段铺进这些帧区间。但 cast 是真实录制的，长度是「命令真实跑多久」，
  与 TTS 语速算出来的帧区间天然不同长。两个选择：
    A. 改 cast（重录/剪）→ 昂贵，且真实操作的节奏不该被配音绑架
    B. 改配音（本脚本）→ 便宜，帧号不动，其他资产零改动
  terminal 选 B：**录制时长是基准，配音按录制结果回填**。

做法与 linear-function 的 tts_refit.py 完全一致（core/lessons.md 311–313 行
记录的「整句回填、帧号不动」先例）：
  - 读 script/timeline.json 的每句时隙（帧 → 秒）
  - 整句重合成（edge-tts），trim 掉首尾静音
  - 装不下时隙 → 按「时长≈k/speed」反推所需语速，重合成一次（上限 MAX_SPEED）
  - 按原帧号放回，重写 script/audio.wav
  - **timeline.json / 分镜表 / 帧号全部不动**

用法：
  ~/.venvs/video-craft/bin/python scripts/tts_refit.py            # 回填
  ~/.venvs/video-craft/bin/python scripts/tts_refit.py --dry-run  # 只看会怎样
  ~/.venvs/video-craft/bin/python scripts/tts_refit.py --report   # 逐句明细

环境变量：VOICE / RATE / MAX_SPEED / MAX_TRIES（见下）
"""
import argparse, hashlib, json, os, sys
import numpy as np

ROOT = os.path.abspath(os.environ.get('VIDEO_CRAFT_ROOT', os.getcwd()))
FPS = 30
SR = 48000
VOICE = os.environ.get('VOICE', 'zh-CN-YunxiNeural')
SPEED = float(os.environ.get('REFIT_SPEED', '1.05'))   # 略快于原速：教学片要跟上操作节奏
MAX_SPEED = float(os.environ.get('MAX_SPEED', '1.35'))
CACHE = f'{ROOT}/audio/cache_refit'
os.makedirs(CACHE, exist_ok=True)


def cache_path(text, speed):
    sig = f'edge|{VOICE}|{speed:.3f}|{text}'
    return f'{CACHE}/{hashlib.sha1(sig.encode()).hexdigest()[:16]}.mp3'


def synth(text, speed):
    """整句 → (float32 48k 单声道, 是否缓存命中)。"""
    import subprocess
    cp = cache_path(text, speed)
    if not os.path.exists(cp):
        import asyncio
        import edge_tts
        rate = f'+{int(round((speed - 1) * 100))}%'
        asyncio.run(edge_tts.Communicate(text, VOICE, rate=rate).save(cp))
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', cp, '-f', 'f32le',
                          '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy(), os.path.exists(cp)


def trim_edges(x, thr=0.004):
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x
    return x[idx[0]:idx[-1] + 1]


def write_wav(path, x, sr):
    import wave
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = np.clip(x, -1, 1)
    pcm = (pcm * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.stack([pcm, pcm], 1).tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='只算适配情况，不出音频')
    ap.add_argument('--report', action='store_true', help='打印每句的时隙/自然时长/采用语速')
    a = ap.parse_args()

    tl_path = f'{ROOT}/script/timeline.json'
    if not os.path.exists(tl_path):
        sys.exit(f'找不到 {tl_path}——先跑 core/tts_build.py')
    tl = json.load(open(tl_path, encoding='utf-8'))
    if tl.get('engine') == 'edge-refit':
        print('⚠ timeline.json 已是 edge-refit；请先用 tts_build.py 重建')
        raise SystemExit(1)
    sents = tl['sentences']
    total = tl['total_frames']
    print(f'时间轴: {len(sents)} 句 / {total} 帧 / {total/FPS:.1f}s'
          f'（engine={tl.get("engine")} voice={tl.get("voice")}）')
    print(f'回填音色: {VOICE} @ {SPEED}（上限 {MAX_SPEED}）\n')

    y = np.zeros(int(total / FPS * SR) + SR, dtype=np.float32)
    rows = []
    n_cached = n_up = n_over = 0
    for s in sents:
        slot = (s['to'] - s['from'] + 1) / FPS
        text = s['text']
        x, cached = synth(text, SPEED)
        n_cached += cached
        x = trim_edges(x)
        dur = len(x) / SR
        used = SPEED
        # 装不下 → 按「时长≈k/speed」反推所需语速，重合成一次
        if dur > slot * 0.995:
            need = min(MAX_SPEED, SPEED * dur / slot)
            if need > SPEED + 0.005:
                x2, c2 = synth(text, need)
                n_cached += c2
                x2 = trim_edges(x2)
                if len(x2) / SR < dur:
                    x, dur, used = x2, len(x2) / SR, need
                    n_up += 1
        if dur > slot:
            n_over += 1
        off = int(round((s['from'] - 1) / FPS * SR))
        y[off:off + len(x)] += x                 # 整句放回原时隙
        rows.append((s['id'], slot, dur, used, dur > slot))

    y = y[: int(total / FPS * SR)]
    peak = float(np.max(np.abs(y))) or 1.0
    y = y / peak * 0.89
    over = [r for r in rows if r[4]]
    print(f'整句回填完成：{len(rows)} 句（缓存命中 {n_cached}）')
    print(f'语速升级：{n_up} 句 ｜ 仍溢出时隙：{len(over)} 句')
    if a.report:
        print(f'\n{"句":5}{"时隙s":>8}{"实际s":>8}{"语速":>7}  溢出')
        for sid, slot, dur, used, ov in rows:
            print(f'{sid:5}{slot:8.2f}{dur:8.2f}{used:7.2f}  {"← 溢出" if ov else ""}')
    if over:
        worst = sorted(over, key=lambda r: r[2] - r[1], reverse=True)[:5]
        print('  溢出最多的 5 句： ' + '  '.join(f'{r[0]}(+{r[2]-r[1]:.2f}s)' for r in worst))
        print('  （句尾多为近静音，轻微溢出一般被下一句的句前留白吸收）')
    if a.dry_run:
        print('\n--dry-run：未写 audio.wav')
        return

    dst = f'{ROOT}/script/audio.wav'
    write_wav(dst, y, SR)
    print(f'\n已写 {dst}（{os.path.getsize(dst)/1e6:.1f} MB，48k 立体声，峰值 0.89）')
    print('timeline.json / 分镜表.md / 帧号：未改动 ✓')
    print('next: scripts/render.sh（帧序列会带上新配音）')


if __name__ == '__main__':
    main()

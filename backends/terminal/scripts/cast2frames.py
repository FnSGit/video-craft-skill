#!/usr/bin/env python3
"""cast2frames —— .cast 时间重映射 + 逐帧终端渲染 + 字幕/光标叠加。

这是 terminal 后端的核心（对应 manim 的 TimedScene + subtitle.py）。

输入：
  casts/<name>.cast            asciinema v3 录制（含精确时间戳）
  script/timeline.json         core/tts_build.py 产出的逐句时间轴（帧号 1 起含端点）
  分镜表.md                    每个 SCxx 的帧区间 + 「源：cast A-B」声明
                               （由 script/storyboard_src.md 经 core/render_storyboard.py 生成）

输出：
  fin_frames/f_%04d.jpg        1280×720@30fps 帧序列（core 三个读帧脚本直接消费）
  renders/<slug>_<ver>.mp4     画面 + script/audio.wav
  .cast_map.json               每个 SCxx 实际用了 cast 的哪段（QC / 复盘用）

时间对齐原则（关键设计，见 backends/terminal/README.md）：
  录制时长是基准，配音按录制结果回填。即：
    - 每个 SCxx 的帧区间来自 timeline.json（TTS 逐句帧号，先跑 tts_build.py）
    - cast 的 A-B 段按帧区间长度**重定时基**：默认原速铺（cast 多长就占多长），
      --speed N 表示源段按 N 倍速播放后铺进帧区间
    - cast 段短于帧区间 → 尾部保持最后一帧（配音还在说、画面等输出，教学片的正常节奏）
    - cast 段长于帧区间 → 截断（打警告）；要完整播放就改分镜的帧区间
  配音与录制的时长矛盾由 scripts/tts_refit.py 解决（整句回填、帧号不动）。

用法：
  cast2frames.py                      # 读 分镜表.md，渲全片
  cast2frames.py --shots SC01:1-120   # 只渲指定镜头（调机用）
  cast2frames.py --dry-run            # 只打印映射表，不出帧
"""
import argparse, json, os, re, subprocess, sys

# ---------------- 画幅 / 终端常量（reference/style-guide.md 的权威值） ----------------
W, H = 1280, 720
FPS = 30
COLS, ROWS = 100, 30          # cast 的窗口尺寸；与 record.sh 的 REC_COLS/REC_ROWS 一致
MARGIN_X = 40                 # 左右安全边距（px）
MARGIN_TOP = 32               # 顶部安全边距（px）
CELL_W = (W - 2 * MARGIN_X) // COLS        # 12 px
CELL_H = (H - 2 * MARGIN_TOP) // ROWS      # 21 px
TERM_W, TERM_H = CELL_W * COLS, CELL_H * ROWS   # 1200×630
TERM_X = (W - TERM_W) // 2
TERM_Y = MARGIN_TOP

# 16 色 ANSI 调色板（xterm 默认，与常见终端一致；录制端用 xterm-256color）
ANSI16 = [
    (0x00, 0x00, 0x00), (0xcd, 0x00, 0x00), (0x00, 0xcd, 0x00), (0xcd, 0xcd, 0x00),
    (0x00, 0x00, 0xee), (0xcd, 0x00, 0xcd), (0x00, 0xcd, 0xcd), (0xe5, 0xe5, 0xe5),
    (0x7f, 0x7f, 0x7f), (0xff, 0x00, 0x00), (0x00, 0xff, 0x00), (0xff, 0xff, 0x00),
    (0x5c, 0x5c, 0xff), (0xff, 0x00, 0xff), (0x00, 0xff, 0xff), (0xff, 0xff, 0xff),
]
DEFAULT_FG = (0xc8, 0xc8, 0xc8)   # 终端默认前景（多数 shell 是亮灰）
DEFAULT_BG = (0x0c, 0x0c, 0x12)   # 终端默认背景：与 remotion 的黑底基调一致
CURSOR_COLOR = (0xa7, 0x8b, 0xfa)  # 光标用 remotion 强调紫，教学片里「你在哪」一眼可见

# 字体：等宽 Fira Code 随 manim 后端安装（brew install --cask font-fira-code）
MONO_CANDIDATES = [
    os.path.expanduser('~/Library/Fonts/FiraCode-Regular.ttf'),
    '/System/Library/Fonts/Menlo.ttc',
    '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
]
# 字幕字体：Noto Sans SC（manim 后端同款）
CN_CANDIDATES = [
    os.path.expanduser('~/Library/Fonts/NotoSansSC[wght].ttf'),
    '/System/Library/Fonts/PingFang.ttc',
]


def _first_exist(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


MONO_FONT = _first_exist(MONO_CANDIDATES)
CN_FONT = _first_exist(CN_CANDIDATES)
# 渲染期加载的字体对象（main() 里赋值；先声明便于类型检查与阅读）
MONO = MONO_SMALL = CN = None
FONT_SIZE = 20                    # Fira Code 20px → advance 12px，正好 = CELL_W
SUB_SIZE = 44                     # 字幕字号（对齐 remotion / manim）
SUB_TOP = 637                     # 字幕带顶（remotion 规范 y637–690）
SUB_MAX_W = 1160                  # 字幕安全区宽（tts_build.py 同款）
CURSOR_VISIBLE_MODE = 800         # pyte 的 DECTCEM（光标可见）模式位


# ---------------- .cast 读取与回放 ----------------
def load_cast(path):
    """返回 [(t, data), ...]，t 为事件结束时刻（秒）。只取输出事件 'o'。"""
    events = []
    t = 0.0
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('{'):
            continue                     # v3 header
        try:
            dt, kind, data = json.loads(line)
        except Exception:
            continue
        if kind == 'x':
            break
        if kind != 'o':
            continue
        t += float(dt)
        events.append((t, data))
    return events


def cast_duration(events):
    return events[-1][0] if events else 0.0


class Playback:
    """把 cast 事件流喂给 pyte 屏幕，按时刻取屏幕快照。

    每个镜头渲染前调 reset()；screen_at(t) 要求 t 单调不减（镜头内部如此）。
    """

    def __init__(self, events):
        import pyte
        self.events = events
        self.screen = pyte.Screen(COLS, ROWS)
        self.stream = pyte.Stream(self.screen)
        self.fed = 0

    def at(self, t):
        while self.fed < len(self.events) and self.events[self.fed][0] <= t:
            self.stream.feed(self.events[self.fed][1])
            self.fed += 1
        return self.screen


# ---------------- 颜色 ----------------
def _hex(s):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def resolve_color(name, default=DEFAULT_FG, bold=False):
    """pyte 的颜色名（'red' / 'ff8700' / 'default'）→ RGB。"""
    if name is None or name == 'default':
        # bold + 默认色 → 终端惯例是提亮到白
        return (0xff, 0xff, 0xff) if bold else default
    if isinstance(name, str) and len(name) == 6 and all(c in '0123456789abcdefABCDEF' for c in name):
        return _hex(name)
    m = {'black': 0, 'red': 1, 'green': 2, 'brown': 3, 'yellow': 3,
         'blue': 4, 'magenta': 5, 'cyan': 6, 'white': 7}.get(name)
    if m is not None:
        return ANSI16[m + (8 if bold else 0)]
    return default


# ---------------- 渲染 ----------------
def render_screen(draw, screen, cursor):
    """把 pyte screen 画到 draw 上（背景由调用方保证已清为 DEFAULT_BG）。"""
    for y in range(ROWS):
        row = screen.buffer[y] if y < len(screen.buffer) else {}
        for x in range(COLS):
            ch = row.get(x)
            if ch is None:
                continue
            if ch.data == ' ' or ch.data == '':
                # 空格只有带背景色时才可见（反显空格是终端里最常见的「块」）
                if ch.reverse:
                    draw.rectangle([TERM_X + x * CELL_W, TERM_Y + y * CELL_H,
                                    TERM_X + (x + 1) * CELL_W, TERM_Y + (y + 1) * CELL_H],
                                   fill=resolve_color(ch.fg, DEFAULT_FG, bold=ch.bold))
                continue
            fg = ch.fg
            if ch.reverse:
                # 反显：前景当背景
                draw.rectangle([TERM_X + x * CELL_W, TERM_Y + y * CELL_H,
                                TERM_X + (x + 1) * CELL_W, TERM_Y + (y + 1) * CELL_H],
                               fill=resolve_color(fg, DEFAULT_FG, bold=ch.bold))
                draw.text((TERM_X + x * CELL_W, TERM_Y + y * CELL_H + 1), ch.data,
                          font=MONO, fill=DEFAULT_BG)
            else:
                draw.text((TERM_X + x * CELL_W, TERM_Y + y * CELL_H + 1), ch.data,
                          font=MONO, fill=resolve_color(fg, DEFAULT_FG, bold=ch.bold))
    # 光标：教学片里很重要（观众要知道「现在敲到哪」）
    if cursor is not None and 0 <= cursor[0] < ROWS and 0 <= cursor[1] < COLS:
        px = TERM_X + cursor[1] * CELL_W
        py = TERM_Y + cursor[0] * CELL_H
        draw.rectangle([px, py, px + CELL_W - 1, py + CELL_H - 2],
                       outline=CURSOR_COLOR, width=2)


def draw_subtitle(draw, text):
    """字幕：44px 白字黑边，y637–690（remotion 规范），超宽自动缩字号。"""
    if not text:
        return
    if not CN:                     # 缺 Noto Sans SC → 不画字幕（main() 已打警告）
        return
    size = SUB_SIZE
    f = CN.get(size)
    while f is not None and f.getlength(text) > SUB_MAX_W and size > 28:
        size -= 2
        f = CN.get(size)
    if f is None:
        return
    x = (W - f.getlength(text)) / 2
    # 黑边 3px：终端画面本身是深底，字幕可读性靠描边保证
    draw.text((x, SUB_TOP + 6), text, font=f, fill=(255, 255, 255),
              stroke_width=3, stroke_fill=(0, 0, 0))


def draw_overlay(draw, text):
    """角标：当前镜头名（教学片的进度锚点，也是 QC 定位问题的依据）。"""
    if not text:
        return
    draw.text((TERM_X, H - 26), text, font=MONO_SMALL, fill=(0x77, 0x77, 0x88))


# ---------------- 分镜解析 ----------------
SHOT_RE = re.compile(r'^##\s+(SC\d+)\s')
FRAME_RE = re.compile(r'帧区间[：:]\s*(\d+)\s*[-–]\s*(\d+)')
SRC_RE = re.compile(r'源[：:]\s*(\S+\.cast)\s+([\d.]+)\s*[-–]\s*([\d.]+)'
                    r'(?:\s*--\s*(stretch|nostretch|speed\s+[\d.]+))?')


def parse_storyboard(path):
    """解析分镜表（render_storyboard.py 已把令牌换成帧号）。
    返回 [{id, from, to, cast, a, b, mode}]；mode ∈ {'stretch','cut','speed:N'}"""
    shots = []
    cur = None
    for line in open(path, encoding='utf-8'):
        m = SHOT_RE.match(line)
        if m:
            if cur:
                shots.append(cur)
            cur = {'id': m.group(1), 'from': None, 'to': None,
                   'cast': None, 'a': None, 'b': None, 'mode': 'stretch'}
            continue
        if cur is None:
            continue
        m = FRAME_RE.search(line)
        if m and cur['from'] is None:
            cur['from'], cur['to'] = int(m.group(1)), int(m.group(2))
            continue
        m = SRC_RE.search(line)
        if m and cur['cast'] is None:
            cur['cast'] = m.group(1)
            cur['a'] = float(m.group(2))
            cur['b'] = float(m.group(3))
            tail = (m.group(4) or '').strip()
            if tail.startswith('speed'):
                cur['mode'] = 'speed:' + tail.split(None, 1)[1]
            elif tail == 'nostretch':
                cur['mode'] = 'cut'
            else:
                cur['mode'] = 'stretch'
    if cur:
        shots.append(cur)
    return shots


def subtitle_at(tl, frame):
    """frame（1 起）当前字幕文本；没有则 None。"""
    for s in tl['sentences']:
        for sb in s['subs']:
            if sb['from'] <= frame <= sb['to']:
                return sb['text']
    return None


# ---------------- 主流程 ----------------
def main():
    global MONO, MONO_SMALL, CN
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='', help='项目根（默认当前目录或 VIDEO_CRAFT_ROOT）')
    ap.add_argument('--shots', default='', help="只渲这些镜头：'SC01:1-120,SC02:121-240'")
    ap.add_argument('--frames-out', default='fin_frames')
    ap.add_argument('--no-audio', action='store_true', help='不出 mp4，只出帧序列')
    ap.add_argument('--no-frames', action='store_true', help='出完 mp4 删掉帧序列')
    ap.add_argument('--dry-run', action='store_true', help='只打印映射表，不出帧')
    ap.add_argument('--ver', default=os.environ.get('VER', 'v1'), help='版本号（renders/<slug>_<ver>.mp4）')
    ap.add_argument('--cursor', default='auto', choices=['auto', 'on', 'off'],
                    help='光标：auto=cast 里光标可见才画；on/off 强制')
    a = ap.parse_args()

    from PIL import Image, ImageDraw, ImageFont
    root = os.path.abspath(a.root or os.environ.get('VIDEO_CRAFT_ROOT', os.getcwd()))
    os.chdir(root)
    if MONO_FONT is None:
        sys.exit('找不到等宽字体：brew install --cask font-fira-code（见 reference/style-guide.md）')
    MONO = ImageFont.truetype(MONO_FONT, FONT_SIZE)
    MONO_SMALL = ImageFont.truetype(MONO_FONT, 14)
    CN = ({s: ImageFont.truetype(CN_FONT, s) for s in range(28, SUB_SIZE + 1, 2)}
          if CN_FONT else {})

    if not os.path.exists('script/timeline.json'):
        sys.exit('找不到 script/timeline.json——先跑 core/tts_build.py')
    if not os.path.exists('config.json'):
        sys.exit('找不到 config.json——项目根不对？用 --root 指定')
    if not os.path.exists('分镜表.md'):
        sys.exit('找不到 分镜表.md——先写 script/storyboard_src.md 再跑 core/render_storyboard.py')
    tl = json.load(open('script/timeline.json', encoding='utf-8'))
    slug = json.load(open('config.json', encoding='utf-8'))['slug']
    total = tl['total_frames']

    shots = parse_storyboard('分镜表.md')
    if a.shots:
        want = {}
        for tok in a.shots.split(','):
            sid, rng = tok.split(':'); lo, hi = re.split(r'[–-]', rng)
            want[sid.strip()] = (int(lo), int(hi))
        for s in shots:
            if s['id'] in want:
                s['from'], s['to'] = want[s['id']]
    shots = sorted((s for s in shots if s['from'] and s['to']), key=lambda s: s['from'])
    if not shots:
        sys.exit('分镜表里没有可渲染的镜头（缺「帧区间」或「源」行）')

    print(f'项目 {root}')
    print(f'镜头 {len(shots)} 个  总帧 {total} = {total/FPS:.1f}s')

    # 覆盖检查：区间应连续无缝。片头 LEAD 帧（timeline.lead，默认 40）是静音黑屏，
    # 分镜从第一句开始即可，不算缺口；片尾 TAIL 由末段延伸到 total_frames 覆盖。
    lead = tl.get('lead', 0)
    gaps = []
    prev_to = lead
    for s in shots:
        if s['from'] != prev_to + 1:
            gaps.append(f'{s["id"]} 起于 f{s["from"]}（上一段结束于 f{prev_to}）')
        prev_to = s['to']
    if prev_to != total:
        gaps.append(f'末段结束于 f{prev_to}，timeline 总帧 {total}')
    if gaps:
        print('⚠ 帧区间未覆盖全片：' + '；'.join(gaps) + '——缺的帧会用黑帧补齐')

    cast_cache = {}
    mapping = []
    for s in shots:
        if s['cast'] is None:
            sys.exit(f'{s["id"]} 没有「源：xxx.cast A-B」行——terminal 的画面必须来自真实录制')
        if s['cast'] not in cast_cache:
            # 分镜里写「casts/session.cast」或「session.cast」都认（后者自动补 casts/）
            cp = s['cast'] if s['cast'].startswith('casts/') else os.path.join('casts', s['cast'])
            if not os.path.exists(cp):
                sys.exit(f'找不到 cast：{cp}（先跑 scripts/record.sh，或手写 .cast）')
            cast_cache[s['cast']] = load_cast(cp)
        n = s['to'] - s['from'] + 1
        src_span = s['b'] - s['a']
        k = 1.0
        if s['mode'].startswith('speed:'):
            k = float(s['mode'].split(':', 1)[1])
            if k <= 0:
                sys.exit(f'{s["id"]} 的 speed 必须 >0，收到 {k}')
            play_frames = int(src_span / k * FPS)
            mode_txt = f'倍速 ×{k}'
        else:
            play_frames = int(src_span * FPS)
            mode_txt = '截断' if s['mode'] == 'cut' else '原速'
        if s['mode'] != 'cut' and play_frames > n:
            print(f'⚠ {s["id"]}: cast 段 {src_span:.2f}s 长于帧区间 {n/FPS:.2f}s —— 尾部将被截断'
                  f'（要完整播放就改帧区间，或加 --speed {src_span/(n/FPS):.2f}）')
        play_frames = min(play_frames, n)
        mapping.append(dict(s, n=n, play_frames=play_frames, pad=n - play_frames,
                            cast_dur=cast_duration(cast_cache[s['cast']])))
        print(f'  {s["id"]}  f{s["from"]}-{s["to"]} ({n}f {n/FPS:.1f}s)  '
              f'← {s["cast"]} {s["a"]:.2f}-{s["b"]:.2f}s [{mode_txt}]'
              + (f'  尾部保持末帧 {n - play_frames}f' if play_frames < n else ''))
    if a.dry_run:
        return

    os.makedirs(a.frames_out, exist_ok=True)
    # 只渲指定镜头时不清空已有帧（调机：避免每次重渲全片）
    if not a.shots:
        for f in os.listdir(a.frames_out):
            if re.match(r'f_\d+\.jpg$', f):
                os.remove(os.path.join(a.frames_out, f))

    img = Image.new('RGB', (W, H), DEFAULT_BG)
    for s in shots:
        n = s['to'] - s['from'] + 1
        pb = Playback(cast_cache[s['cast']])
        for i in range(n):
            t = min(s['b'], s['a'] + i / FPS)
            screen = pb.at(t)
            cursor = None
            if a.cursor == 'on' or (a.cursor == 'auto' and CURSOR_VISIBLE_MODE in screen.mode):
                cursor = (screen.cursor.y, screen.cursor.x)
            draw = ImageDraw.Draw(img)
            img.paste(DEFAULT_BG, (0, 0, W, H))
            render_screen(draw, screen, cursor)
            frame = s['from'] + i
            draw_subtitle(draw, subtitle_at(tl, frame))
            draw_overlay(draw, s['id'])
            img.save(os.path.join(a.frames_out, f'f_{frame:04d}.jpg'), quality=92)
        print(f'  {s["id"]}: {n} 帧已写（cast 播到 {min(s["b"], s["a"] + n / FPS):.2f}s）')

    # 缝隙帧用黑帧补齐（QC 脚本读缺帧会直接崩）
    # ⚠ os.listdir 只列文件名（如 f_0042.jpg），帧号从文件名解析
    have = set()
    for f in os.listdir(a.frames_out):
        m = re.match(r'f_(\d+)\.jpg$', f)
        if m:
            have.add(int(m.group(1)))
    missing = [i for i in range(1, total + 1) if i not in have]
    if missing:
        print(f'⚠ {len(missing)} 帧未覆盖（f{missing[0]}…f{missing[-1]}），用黑帧补齐')
        for i in missing:
            Image.new('RGB', (W, H), DEFAULT_BG).save(
                os.path.join(a.frames_out, f'f_{i:04d}.jpg'), quality=92)

    json.dump({'shots': mapping}, open('.cast_map.json', 'w'), ensure_ascii=False, indent=1)

    if a.no_audio:
        print(f'frames only: {a.frames_out}/ ({len(os.listdir(a.frames_out))} 帧)')
        return

    os.makedirs('renders', exist_ok=True)
    mp4 = f'renders/{slug}_{a.ver}.mp4'
    audio = 'script/audio.wav'
    has_audio = os.path.exists(audio)
    cmd = ['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS),
           '-i', f'{a.frames_out}/f_%04d.jpg']
    if has_audio:
        cmd += ['-i', audio]
    cmd += ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-r', str(FPS)]
    if has_audio:
        cmd += ['-c:a', 'aac', '-b:a', '128k', '-shortest']
    cmd += [mp4]
    subprocess.run(cmd, check=True)
    if not os.path.exists(mp4) or os.path.getsize(mp4) == 0:
        sys.exit('RENDER FAILED: mp4 为空')
    if a.no_frames:
        for f in os.listdir(a.frames_out):
            if re.match(r'f_\d+\.jpg$', f):
                os.remove(os.path.join(a.frames_out, f))
    print(f'done: {mp4} + {a.frames_out}/ ({len(os.listdir(a.frames_out))} 帧)')


if __name__ == '__main__':
    main()

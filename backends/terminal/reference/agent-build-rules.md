# Terminal 后端构建规则（派 agent 用）

> 用途：阶段 5b 派构建 agent 时，把本文件作为构建协议。
> terminal 后端的构建 = **写命令序列 + 录制 + 写分镜**，不是写渲染代码。
> 画面是录出来的，agent 的职责是「让录制可复现、可剪、不出假」。

---

## 〇、三条不可妥协的铁律

1. **命令必须真能跑**：`recordings/commands.sh` 里的每条命令，在干净环境里
   （临时 HOME + 钉死 PATH）重放，输出必须与 cast 一致。
   **不得手写 .cast、不得改 cast 里的输出文本、不得用 `echo` 假装命令输出。**
2. **输出不得造假**：版本号、路径、进度、报错必须是那次真实执行的产物。
   需要特定输出 → 构造能产出该输出的命令（如指定版本号安装），而不是改文本。
3. **无个人信息泄漏**：cast 里不得出现 `/Users/<你>/`、真实主机名、
   API token、邮箱。`record.sh` 的隔离环境就是为这条设计的。

> 违反任一条 = 教学片失信。观众照着你敲发现不一样，这条片子就废了。

---

## 一、构建产物（每个 SC 段）

```text
recordings/
├── commands.sh          # 要演示的命令序列（可复现，入库）
├── setup.sh             # 可选：录制前的环境准备（建干净 venv 等）
└── MANIFEST.md          # 每个 SCxx 用了哪段 cast + 为什么这么切
casts/
├── session.cast         # asciinema 产出（入库——它是源资产）
└── ...
script/
├── storyboard_src.md    # 分镜源（帧区间 + 源段声明）
└── 分镜表.md             # render_storyboard.py 产出
```

**`.cast` 必须入库**：它是 terminal 后端的「源码」。丢了就要重录，
而重录不一定复现同样的输出（版本会变、耗时会变）。

---

## 二、录制流程

### 1. 写 `recordings/commands.sh`

```bash
# 每打一条命令前 sleep——观众要看清你敲了什么
sleep 1
say '$ python3 --version'
sleep 0.8
python3 --version
```

要点：
- 命令本身让 shell 执行（观众看到的是真实回显），**不要 `echo` 出命令再跑**
  ——那样光标不动、没有敲键的节奏感
- 长命令（`npm install`）前多 sleep，让观众有时间读完上一屏
- 结尾 `echo` 一个空行，别让提示符停在末两行（会被字幕压住）
- 需要特定版本 → 在 `setup.sh` 里装好，`commands.sh` 里只演示

### 2. 录制

```bash
scripts/record.sh session                    # 用默认 recordings/commands.sh
scripts/record.sh session recordings/x.sh    # 指定别的命令文件
```

`record.sh` 会自动：
- 建隔离环境（`mktemp -d` 的 HOME + 钉死 PATH + `PS1='$ '` + `USER=student`）
- `TERM=xterm-256color`、`--window-size 100x30`
- 打印 cast 的事件清单（`0.85s $ python3 --version` …）——**写分镜靠这个**

### 3. 写分镜的「源」行

照着事件清单切：

```markdown
## SC01  确认版本
- 帧区间：{S01.from}-{S02.to}
- 源：casts/session.cast 0.85-2.40
```

切段原则：
- **起秒**放在命令敲下之前 0.2–0.5s（观众要先看到命令本身）
- **止秒**放在输出落定之后 0.3–0.5s（别切在输出中间）
- 一段 = 一条完整命令；进度条不要切

---

## 三、自检（每个 SC 必做）

```bash
# 1. 只渲这个镜头（快）
~/.venvs/video-craft/bin/python scripts/cast2frames.py --shots SC01:1-120

# 2. 出静帧目检（终端画面是否干净、字幕是否压关键行）
scripts/still.sh 60 /tmp/stills

# 3. 干净环境重放验证（铁律 1）
REC_CLEAN=1 scripts/record.sh verify_<SC 名>
diff <(asciinema cat casts/session.cast) <(asciinema cat casts/verify_<SC 名>.cast) \
  || echo "⚠ 输出不一致——检查是否依赖了本机状态"
```

> `diff` 通常不会完全相同（时间戳不同、耗时不同）。
> 看的是**内容**：版本号、路径、错误信息是否一致。
> 时间戳行可以用 `asciinema cat` 过滤掉再比。

---

## 四、禁止事项

| 不要 | 为什么 |
|---|---|
| 手写 `.cast` JSON | 那就是 CodeBlock 方案的变种，违背「真终端」 |
| `echo 'Success'` 假装命令成功 | 造假输出 |
| 录 `vim` / `less` / `htop` 全屏 TUI | 光标序列会让画面乱跳；要演示 TUI 就单独一段并 `--cursor off` |
| 在 `commands.sh` 里 `cd` 到个人目录 | 泄漏路径 + 换机器就废 |
| 用 `clear` 清屏后接新命令 | 观众丢失上下文；要换语境就切 SCxx |
| 依赖本机已装的包 | 换机器/别人跑就复现不了 |
| 一段 cast 超过 20s | 观众等输出等到无聊；拆成「命令开始」+「输出落定」 |

---

## 五、MANIFEST.md 格式

每个 SC 段一行，说明「为什么这么切」——QC 和复盘时靠它：

```markdown
# 录制清单

| SC | cast 段 | 命令 | 为什么这么切 |
|---|---|---|---|
| SC01 | session.cast 0.85-2.40 | `python3 --version` | 短命令，2 句解说够 |
| SC02 | session.cast 3.10-11.80 | `uv venv /tmp/vc-demo` | 建环境耗时 8s，用 --speed 1.5 压到 5.3s |
| SC03 | session.cast 12.20-24.60 | `uv pip install rich` | 装包有进度条，不能切 |
```

---

## 六、多 agent 并行构建的隔离

terminal 后端的并行单位是 **SC 段组**（如 G01 = SC01–SC05）。

**一个目录一个写者**：
- 每个 agent 只写自己组的 `recordings/G0X_commands.sh` 和自己组的分镜段
- `casts/` 是共享只读区（主会话统一录制），agent 不录
- 或者：每个 agent 录自己的 cast 文件（`casts/G0X.cast`），文件名不冲突

> ⚠ `casts/session.cast` 这种共享文件名，两个 agent 同时录会互相覆盖
> （core/lessons.md 228–230 行记录过同类事故）。

---

## 七、交付前 checklist

- [ ] `recordings/commands.sh` 在隔离环境里能从头跑到尾
- [ ] `casts/*.cast` 已入库
- [ ] 分镜表帧区间连续无缝覆盖全片（`cast2frames.py` 会打警告）
- [ ] 每个 SC 出了静帧并目检过
- [ ] `grep -r '/Users/' casts/ script/` 无命中
- [ ] `MANIFEST.md` 每段都有「为什么这么切」
- [ ] 跑过一遍 `scripts/render.sh` 出 mp4 + `fin_frames/`

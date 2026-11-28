# terminal 后端分镜源（供 core/render_storyboard.py 做令牌替换）
#
# 与 remotion / manim 的根本差异：分镜单元是「一条命令及其输出」，
# 而画面来自 casts/ 里的真实录制片段。所以每个分镜单元声明三件事：
#   1. 帧区间：哪些帧归这个镜头（用 {Sxx.from}-{Sxx.to} 令牌，来自 timeline.json）
#   2. 源：哪个 cast 文件的哪段时间（cast 内的秒数区间）
#   3. 落点：cast 时间如何铺进帧区间（默认原速；--speed N 倍速）
#
# 时间对齐的总原则见 backends/terminal/README.md「录制与配音的对齐」：
#   录制时长是基准，配音按录制结果回填（tts_refit.py），帧号不动。
#
# ⚠ 下面的「源」秒数是**示例值**，对应 template/recordings/commands.sh 的一次录制。
#   你自己的录制时长必然不同——照 scripts/record.sh 打印的「cast 事件」清单改这些数。

# 《term-demo》分镜（terminal 后端）

## 全局约束
- 分镜单元：一条命令及其输出（SCxx）
- 画幅：1280×720 @ 30fps，黑底白字（对齐 remotion / manim）
- 终端：100×30 字符，安全区见 reference/style-guide.md
- 字幕：44px 白字黑边 y637–690，会压住终端第 29–30 行——命令末尾留空行
- 每条命令必须真能跑、输出不得造假（见 reference/agent-build-rules.md）

## SC01  确认版本
- 解说：这台机器上已经有 Python 了|我们先确认它的版本
- 帧区间：{S01.from}-{S02.to+30}
- 源：casts/session.cast 0.0-2.20

## SC02  建环境
- 解说：uv 是 Python 的包管理器|一条命令就能把项目环境建好
- 帧区间：{S03.from}-{S04.to+30}
- 源：casts/session.cast 2.20-5.00

## SC03  装依赖
- 解说：依赖装完|这个项目就可以直接跑了
- 帧区间：{S05.from}-{S06.to+100}
- 源：casts/session.cast 5.00-10.16 --speed 1.2

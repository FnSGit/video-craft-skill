# terminal 后端分镜源（供 core/render_storyboard.py 做令牌替换）
#
# 每个分镜单元声明：帧区间（来自 timeline.json）+ 源（cast 内秒数区间）+ 落点（倍速）。
# 时间对齐原则见 backends/terminal/README.md「录制与配音的对齐」。

# 《term-demo》分镜（terminal 后端）

## 全局约束
- 分镜单元：一条命令及其输出（SCxx）
- 画幅：1280×720 @ 30fps，黑底白字
- 终端：100×30 字符，安全区见 reference/style-guide.md
- 字幕：44px 白字黑边 y637–690，会压住终端第 29–30 行——命令末尾留空行
- 每条命令必须真能跑、输出不得造假（见 reference/agent-build-rules.md）

## SC01  确认版本
- 解说：这台机器上已经有 Python 了|我们先确认它的版本
- 帧区间：{S01.from}-{S02.to+30}
- 源：casts/session.cast 0.0-2.40

## SC02  建环境
- 解说：uv 是 Python 的包管理器|一条命令就能把项目环境建好
- 帧区间：{S03.from}-{S04.to+30}
- 源：casts/session.cast 2.40-4.90

## SC03  装依赖
- 解说：依赖装完|这个项目就可以直接跑了
- 帧区间：{S05.from}-{S06.to+100}
- 源：casts/session.cast 4.90-12.75 --speed 1.2

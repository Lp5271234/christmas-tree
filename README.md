# 极光粒子圣诞树

**▶ 在线观看（网页播放器）：<https://lp5271234.github.io/christmas-tree/>**

[![成片关键帧](previews/final.jpg)](https://lp5271234.github.io/christmas-tree/)

| 规格 | 文件 | 体积 | 说明 |
| --- | --- | --- | --- |
| 1080p60 · CRF16 | [`previews/christmas_tree.mp4`](previews/christmas_tree.mp4) | 19.7 MB | 默认播放版，1920×1080 原生渲染，≈8.3 Mbps |
| 1440p60 · CRF18 | [`previews/christmas_tree_1440p60.mp4`](previews/christmas_tree_1440p60.mp4) | 23.2 MB | 超清母版，高 DPI/大屏用 |
| 720p30 · CRF18 | [`previews/christmas_tree_720p.mp4`](previews/christmas_tree_720p.mp4) | 8.5 MB | 早期版本，省流对照 |

画质对比（同为 1:1 像素裁切，左旧 720p 全屏放大 / 右 1080p 原生重渲）：[`previews/compare_720_vs_1080.png`](previews/compare_720_vs_1080.png)

> 高清版用的是**同一份 `christmas_tree.py`**，只是把 `--width/--height/--fps` 提到 1920×1080/60，并收紧编码参数（CRF16、aq-mode=3）。脚本内所有几何都按 `sx/sy` 缩放，所以高分辨率是真正多出来的细节，不是把 720p 放大。

---

这是按用户提供的 20 秒源视频重新编写的程序动画，不是把原视频贴进页面，也不调用付费生成服务。画面由 NumPy 逐帧计算：深蓝光 Aurora 夜空、远山、星点与飘雪、粒子锥形树、七圈螺旋光带、八芒星、彩球、水面椭圆涟漪和微弱倒影，左侧保留代码装饰，后段淡入 **Merry Christmas**。

## 运行

1. 安装 Python 3.10+，然后安装依赖：`python3 -m pip install -r requirements.txt`。
2. 安装 FFmpeg，并确认 `ffmpeg` 在 PATH 中；只有关键帧导出还额外使用 ImageMagick 的 `convert`。
3. 在本文件夹执行：
   - 完整视频：`python3 christmas_tree.py --output christmas_tree.mp4`
   - 导出并播放：`python3 christmas_tree.py --output christmas_tree.mp4 --play`（需要 ffplay）
   - 九个关键帧：`python3 christmas_tree.py --stills`（需要 ImageMagick）

默认输出 1280×720、30fps、20 秒、无音轨的 H.264 MP4。可添加 `--width 960 --height 540 --fps 24` 降低渲染开销；宽高须能被 4 整除。`--duration` 可改，但 20 秒时间轴的视觉效果按原版调校，不建议缩短。

## 20 秒时间轴

- **0–1.2 秒**：星点从夜空落向水面，极光和星空已存在，树尚未形成。
- **1.2–3.5 秒**：光点沿螺旋移动，地面出现椭圆涟漪，低矮光树开始生长。
- **3.5–7.4 秒**：粒子锥体和七圈螺旋逐渐升高，顶部星芒持续呼吸闪烁。
- **7.4–10.1 秒**：树体接近完整，红、金、蓝、绿彩球分批亮起。
- **9.3–11.1 秒**：底部 Merry Christmas 淡入，与装饰出现重叠。
- **11.1–20 秒**：完整树保持旋转、闪烁、飘雪、极光和涟漪动画，没有突然切镜或消失。

## 文件

- `christmas_tree.py`：全部动画、粒子、光效、时间轴与导出逻辑。
- `assets/sprites.npz`：代码装饰和祝福语的透明字形资源，运行不需要系统字体。
- `assets/code.txt`：左侧代码装饰的文字源。
- `previews/`：实际程序渲染的关键帧，供快速检查。
- `verification.md`：本次实际运行和画面验收记录。

实现采用固定随机种子，重复运行结果一致；原视频音乐未复制，成品为纯视觉版本。动画与原版是程序近似复刻，不是逐像素拷贝。

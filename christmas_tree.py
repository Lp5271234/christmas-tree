#!/usr/bin/env python3
"""极光粒子圣诞树：纯程序绘制，不读取或播放源视频。

依赖：numpy、scipy；导出 MP4 需要 ffmpeg，播放需要 ffplay。
示例：
    python3 christmas_tree.py --stills
    python3 christmas_tree.py --output christmas_tree.mp4
    python3 christmas_tree.py --output christmas_tree.mp4 --play
"""
from __future__ import annotations
import argparse
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from scipy.ndimage import gaussian_filter

TAU = 2.0 * math.pi
ROOT = Path(__file__).resolve().parent


def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def smoothstep(a, b, x):
    if a == b:
        return float(x >= b)
    u = clamp01((x - a) / (b - a))
    return u * u * (3.0 - 2.0 * u)


def ease_out(x):
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


class ChristmasTree:
    """固定随机种子，所有画面均由几何、粒子和时间函数生成。"""

    def __init__(self, width=1280, height=720, duration=20.0, fps=30):
        if width % 4 or height % 4:
            raise ValueError("宽和高必须能被 4 整除，以便生成柔光层")
        self.w, self.h = width, height
        self.duration, self.fps = duration, fps
        self.sx, self.sy = width / 1280.0, height / 720.0
        self.rng = np.random.default_rng(20261225)
        self.cx, self.base_y = 650 * self.sx, 574 * self.sy
        self._make_particles()
        self._make_stars()
        self._make_backgrounds()
        self._make_vignette()
        self._load_sprites()

    def _make_particles(self):
        n = 4700
        self.p_h = self.rng.random(n)
        self.p_a = self.rng.uniform(0, TAU, n)
        self.p_r = np.sqrt(self.rng.random(n))
        self.p_phase = self.rng.uniform(0, TAU, n)
        self.p_speed = self.rng.uniform(1.2, 4.5, n)
        self.p_size = self.rng.uniform(0.45, 1.35, n)
        tint = self.rng.random(n)
        self.p_color = np.empty((n, 3), np.float32)
        self.p_color[:] = (205, 225, 255)
        self.p_color[tint < .22] = (255, 255, 246)
        self.p_color[tint > .86] = (150, 193, 255)
        # 螺旋光带独立采样，确保线条连续。
        self.line_h = np.linspace(0, 1, 1900, dtype=np.float32)
        # 彩球的位置固定，只在后半段逐渐显现。
        m = 42
        self.o_h = self.rng.uniform(.10, .88, m)
        self.o_a = self.rng.uniform(0, TAU, m)
        self.o_phase = self.rng.uniform(0, TAU, m)
        palette = np.array([(255, 55, 55), (255, 185, 55), (80, 150, 255),
                            (255, 210, 100), (90, 225, 170)], np.float32)
        self.o_color = palette[self.rng.integers(0, len(palette), m)]
        self.snow = self.rng.random((210, 4))

    def _make_stars(self):
        n = 290
        self.star_x = self.rng.uniform(0, self.w, n)
        self.star_y = self.rng.uniform(0, self.h * .62, n)
        self.star_phase = self.rng.uniform(0, TAU, n)
        self.star_size = self.rng.uniform(.25, 1.15, n)

    def _make_vignette(self):
        y, x = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        dx = (x / self.w - .5) * 1.25
        dy = (y / self.h - .5) * 1.05
        self.vignette = clamp01(1.10 - .52 * (dx * dx + dy * dy))[..., None]

    def _background(self, t):
        """低分辨率计算极光，再放大；比逐像素后期特效更轻。"""
        w, h = self.w // 2, self.h // 2
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        x /= w
        y /= h
        sky = np.zeros((h, w, 3), np.float32)
        top = np.array((2, 6, 18), np.float32)
        horizon = np.array((10, 24, 39), np.float32)
        blend = clamp01(y / .66)[..., None]
        sky[:] = top + (horizon - top) * blend
        # 绿色、青色和紫色三组极光帘幕，随时间缓慢起伏。
        ribbons = [
            (.16 + .052*np.sin(5*x + t*.15) + .025*np.sin(13*x - t*.11), .055, (24, 142, 102), .80),
            (.24 + .045*np.sin(4*x - t*.12 + 1.4), .070, (25, 93, 113), .65),
            (.11 + .070*np.sin(3.4*x + t*.10 + 3.0), .072, (116, 35, 135), .62),
            (.29 + .040*np.sin(6*x + t*.08 + 2.0), .050, (92, 27, 105), .35),
        ]
        curtain = .72 + .28*np.sin(x*83 + np.sin(x*17+t*.12)*2.0)**2
        for center, width, color, strength in ribbons:
            band = np.exp(-((y-center)/width)**2) * curtain
            band *= clamp01((.61-y)/.16)
            sky += band[..., None] * np.array(color, np.float32) * strength
        # 远山和地平线雪光。
        ridge = .565 + .018*np.sin(x*19) + .011*np.sin(x*47+1.2) + .008*np.sin(x*83)
        mountain = y > ridge
        sky[mountain] = sky[mountain] * .18 + np.array((3, 9, 16), np.float32)
        snowline = np.exp(-((y-.577)/.009)**2)
        sky += snowline[..., None] * np.array((17, 25, 34), np.float32)
        # 暗色水面，保留极光色彩的微弱横向反光。
        water = y > .60
        wy = (y-.60)/.40
        water_base = np.array((5, 15, 24), np.float32)[None, None, :] * (1-.45*wy[..., None])
        sky[water] = water_base[water]
        shimmer = (np.sin(x*95 + y*340 + t*.6)*.5+.5) * np.exp(-wy*5)
        sky += (water * shimmer * .75)[..., None] * np.array((5, 15, 20), np.float32)
        return np.repeat(np.repeat(sky, 2, axis=0), 2, axis=1)

    def _make_backgrounds(self):
        # 每秒三张三线性插值，20 秒也只需约 50 MB 临时内存。
        self.bg_times = np.linspace(0, self.duration, int(self.duration*3)+1)
        self.backgrounds = [np.clip(self._background(float(t)), 0, 255).astype(np.uint8) for t in self.bg_times]

    def _load_sprites(self):
        data = np.load(ROOT / 'assets' / 'sprites.npz')
        self.title = data['title_alpha'].astype(np.float32) / 255.0
        self.code = data['code_alpha'].astype(np.float32) / 255.0
        self.title_glow = gaussian_filter(self.title, 5)

    @staticmethod
    def _plot(layer, x, y, colors, intensity=1.0):
        """亚像素双线性点绘制；全部索引一次性矢量化累加。"""
        h, w = layer.shape[:2]
        x = np.asarray(x)
        y = np.asarray(y)
        c = np.broadcast_to(np.asarray(colors, np.float32), (x.size, 3))
        power = np.broadcast_to(np.asarray(intensity, np.float32), x.shape)
        valid = (x >= 0) & (x < w-1) & (y >= 0) & (y < h-1) & (power > 0)
        if not valid.any():
            return
        x, y, c, power = x[valid], y[valid], c[valid], power[valid]
        x0, y0 = x.astype(np.int32), y.astype(np.int32)
        fx, fy = x-x0, y-y0
        for dx, dy, weight in ((0,0,(1-fx)*(1-fy)), (1,0,fx*(1-fy)),
                               (0,1,(1-fx)*fy), (1,1,fx*fy)):
            for channel in range(3):
                np.add.at(layer[:, :, channel], (y0+dy, x0+dx), c[:, channel]*power*weight)

    def _circle(self, layer, x, y, radius, color, alpha=1.0):
        r = max(1, int(math.ceil(radius*2.4)))
        x0, x1 = max(0, int(x)-r), min(self.w, int(x)+r+1)
        y0, y1 = max(0, int(y)-r), min(self.h, int(y)+r+1)
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d2 = ((xx-x)**2 + (yy-y)**2) / max(radius*radius, .01)
        a = np.exp(-d2*2.1) * alpha
        layer[y0:y1, x0:x1] += a[..., None] * np.asarray(color, np.float32)

    def _blend_sprite(self, scene, alpha, x, y, opacity=1.0, color=(225, 235, 255), glow=None):
        h, w = alpha.shape
        x, y = int(x), int(y)
        sx0, sy0 = max(0, -x), max(0, -y)
        sx1, sy1 = min(w, self.w-x), min(h, self.h-y)
        if sx0 >= sx1 or sy0 >= sy1:
            return
        yy, xx = y+sy0, x+sx0
        a = alpha[sy0:sy1, sx0:sx1, None] * opacity
        scene[yy:yy+sy1-sy0, xx:xx+sx1-sx0] += a * np.asarray(color, np.float32)
        if glow is not None:
            g = glow[sy0:sy1, sx0:sx1, None] * opacity
            scene[yy:yy+sy1-sy0, xx:xx+sx1-sx0] += g * np.asarray((100, 145, 220), np.float32)

    def _tree_positions(self, h, a, radial, t, growth):
        height = 470*self.sy * (.10 + .90*ease_out(growth))
        radius = 218*self.sx * (.30 + .70*ease_out(growth))
        r = radius * (1-h) * radial
        angle = a + t*.10*(1-h)  # 缓慢旋转，顶部相对稳定。
        x = self.cx + r*np.cos(angle)
        y = self.base_y - h*height + r*np.sin(angle)*.215
        return x, y, angle

    def render(self, t):
        # 背景按 1/3 秒缓存并插值，连续无跳帧。
        pos = min(t/self.duration*(len(self.backgrounds)-1), len(self.backgrounds)-1.00001)
        i = int(pos)
        f = pos-i
        scene = self.backgrounds[i].astype(np.float32)*(1-f) + self.backgrounds[i+1].astype(np.float32)*f
        light = np.zeros_like(scene)

        # 星空闪烁与飘雪。
        tw = .22 + .55*(.5+.5*np.sin(t*1.4+self.star_phase))
        self._plot(light, self.star_x, self.star_y, (190, 215, 255), tw*self.star_size)
        sx = (self.snow[:, 0]*self.w + np.sin(t*.55+self.snow[:, 1]*TAU)*18*self.sx) % self.w
        sy = (self.snow[:, 1]*self.h + t*(9+self.snow[:, 2]*15)*self.sy) % self.h
        snow_a = .12 + self.snow[:, 3]*.45
        self._plot(light, sx, sy, (220, 235, 255), snow_a)

        growth = smoothstep(1.15, 9.6, t)
        tree_alpha = smoothstep(1.0, 2.0, t)
        if tree_alpha > 0:
            x, y, angle = self._tree_positions(self.p_h, self.p_a, self.p_r, t, growth)
            shimmer = .28 + .88*(.5+.5*np.sin(t*self.p_speed+self.p_phase))**3
            depth = .45 + .55*(.5+.5*np.sin(angle))
            self._plot(light, x, y, self.p_color, shimmer*depth*self.p_size*tree_alpha)
            # 七圈螺旋光带；亮点沿光带流动。
            la = TAU*7*self.line_h + t*.45
            lr = np.ones_like(self.line_h)
            lx, ly, lang = self._tree_positions(self.line_h, la, lr, t, growth)
            line_a = (.46 + .36*np.sin(self.line_h*45-t*2.2)**2)*tree_alpha
            self._plot(light, lx, ly, (225, 240, 255), line_a)
            # 树在冰面上的倒影，压扁且低亮度，不做夸张镜面。
            ry = self.base_y + (self.base_y-y)*.34
            self._plot(light, x, ry, self.p_color, shimmer*.055*tree_alpha)

            # 彩球从 7.4 秒起分批亮起。
            ox, oy, oa = self._tree_positions(self.o_h, self.o_a, np.ones_like(self.o_h), t, growth)
            appear = smoothstep(7.4, 10.1, t)
            for j in range(len(self.o_h)):
                local = smoothstep(7.2 + self.o_h[j]*1.5, 8.3 + self.o_h[j]*1.5, t)
                if local <= 0:
                    continue
                pulse = .65 + .35*math.sin(t*1.7+self.o_phase[j])**2
                self._circle(light, ox[j], oy[j], (2.3+1.3*local)*self.sx,
                             self.o_color[j], local*pulse*1.25)
                self._circle(light, ox[j]-1, oy[j]-1, 1.0*self.sx, (255,255,245), local*.8)

            # 当前生长端是沿螺旋移动的亮点，最终停留在树顶。
            head_h = 1.0  # 星芒始终锚定当前树顶，不绕到树身侧面
            ha = TAU*7*head_h + t*.45
            hx, hy, _ = self._tree_positions(np.array([head_h]), np.array([ha]), np.array([1.]), t, growth)
            hx, hy = float(hx[0]), float(hy[0])
        else:
            # 开场流星从天空落向未来树底。
            u = ease_out(t/1.25)
            hx = self.cx + math.sin(t*3.0)*20*self.sx*(1-u)
            hy = (225 + 340*u)*self.sy
            growth = 0.0

        # 顶部八芒星：呼吸光晕、长轴星芒和细斜芒。
        star_power = .80 + .20*math.cos(t*2.1)
        self._circle(light, hx, hy, 30*self.sx, (120,180,255), .32*star_power)
        self._circle(light, hx, hy, 10*self.sx, (230,245,255), 1.8*star_power)
        for k in range(8):
            a = k*math.pi/4
            length = (82 if k%2==0 else 38)*self.sx*(.90+.10*math.sin(t*1.7))
            xx = hx + np.linspace(-length, length, 90)*math.cos(a)
            yy = hy + np.linspace(-length, length, 90)*math.sin(a)
            profile = np.linspace(0, 1, 90)
            profile = np.minimum(profile, 1-profile)*2
            self._plot(light, xx, yy, (235,248,255), profile**3*1.5*star_power)

        # 地面同心椭圆涟漪。
        ripple_alpha = smoothstep(.8, 2.4, t)
        for k in range(7):
            radius = (70+k*40 + 8*math.sin(t*.8+k))*self.sx
            a = np.linspace(0, TAU, 420)
            rx = self.cx + radius*np.cos(a)
            ry = self.base_y + 13*self.sy + radius*.14*np.sin(a)
            power = (.08+.10*(.5+.5*math.sin(t*1.5-k))) * ripple_alpha
            self._plot(light, rx, ry, (160,205,235), power)

        # 低分辨率柔光，保留粒子清晰核心。
        small = light.reshape(self.h//4, 4, self.w//4, 4, 3).sum(axis=(1,3))
        small = gaussian_filter(small, sigma=(1.35, 1.35, 0))
        bloom = np.repeat(np.repeat(small, 4, axis=0), 4, axis=1)
        scene = (scene + light + bloom*.72) * self.vignette

        # 左侧代码与后段祝福语都是透明资源，不依赖系统字体。
        code_opacity = .34*(.85+.15*math.sin(t*.3))
        self._blend_sprite(scene, self.code, 25*self.sx, 112*self.sy, code_opacity)
        title_alpha = smoothstep(9.3, 11.1, t)
        if title_alpha > 0:
            tw, th = self.title.shape[1], self.title.shape[0]
            self._blend_sprite(scene, self.title, (self.w-tw*self.sx)/2, 606*self.sy,
                               title_alpha*.95, (245,247,255), self.title_glow)
        return np.clip(scene, 0, 255).astype(np.uint8)

    def export_stills(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        times = [0, 1.5, 3, 5, 8, 10, 12, 15, 19.5]
        for t in times:
            frame = self.render(t)
            path = folder / f'frame_{t:04.1f}.png'
            proc = subprocess.run(['convert', '-size', f'{self.w}x{self.h}', '-depth', '8',
                                   'rgb:-', str(path)], input=frame.tobytes(), check=True)
            print(f'已输出 {path}')

    def export_video(self, output, crf=18):
        output.parent.mkdir(parents=True, exist_ok=True)
        frames = int(round(self.duration*self.fps))
        command = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                   '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{self.w}x{self.h}',
                   '-r', str(self.fps), '-i', '-', '-an', '-c:v', 'libx264',
                   '-preset', 'medium', '-crf', str(crf), '-pix_fmt', 'yuv420p',
                   '-movflags', '+faststart', str(output)]
        proc = subprocess.Popen(command, stdin=subprocess.PIPE)
        started = time.time()
        try:
            for n in range(frames):
                proc.stdin.write(self.render(n/self.fps).tobytes())
                if n % self.fps == 0:
                    print(f'\r渲染 {n//self.fps:02d}/{int(self.duration)} 秒', end='', flush=True)
            proc.stdin.close()
            code = proc.wait()
            if code:
                raise RuntimeError(f'ffmpeg 退出码 {code}')
        except Exception:
            proc.kill()
            raise
        print(f'\n已输出 {output}（{time.time()-started:.1f} 秒）')


def main():
    parser = argparse.ArgumentParser(description='复刻极光、螺旋粒子圣诞树与 20 秒生长动画')
    parser.add_argument('--width', type=int, default=1280)
    parser.add_argument('--height', type=int, default=720)
    parser.add_argument('--duration', type=float, default=20.0)
    parser.add_argument('--fps', type=int, default=30)
    parser.add_argument('--output', type=Path, help='导出 MP4 路径')
    parser.add_argument('--stills', action='store_true', help='导出九个阶段的关键帧到 previews/')
    parser.add_argument('--play', action='store_true', help='导出完成后使用 ffplay 播放')
    args = parser.parse_args()
    if not args.output and not args.stills:
        parser.error('请指定 --output 输出视频，或使用 --stills 输出关键帧')
    tree = ChristmasTree(args.width, args.height, args.duration, args.fps)
    if args.stills:
        tree.export_stills(ROOT / 'previews')
    if args.output:
        tree.export_video(args.output)
        if args.play:
            subprocess.run(['ffplay', '-autoexit', str(args.output)], check=True)


if __name__ == '__main__':
    main()

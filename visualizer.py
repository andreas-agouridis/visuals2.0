import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio
import imageio_ffmpeg
import subprocess
import math
import random
import os


class Visualizer:
    def __init__(self, audio_path, artwork_path, song_name, artist_name, colors):
        self.audio_path = os.path.abspath(audio_path)
        self.artwork_path = os.path.abspath(artwork_path)
        self.song_name = song_name
        self.artist_name = artist_name
        self.colors = [self._hex_to_rgb(c) for c in colors]
        self.fps = 30
        self.width = 1920
        self.height = 1080

        self._load_audio()
        self._compute_band_energies()
        self._load_artwork()
        self._init_particles()

        self._smoothed_bands = np.zeros(self.n_bands, dtype=np.float32)
        self._frame_count = 0

    def _hex_to_rgb(self, hex_color):
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    def _load_audio(self):
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [
            ffmpeg, '-i', self.audio_path,
            '-f', 'f32le', '-acodec', 'pcm_f32le',
            '-ar', '44100', '-ac', '1', '-'
        ]
        result = subprocess.run(cmd, capture_output=True)
        self.audio_data = np.frombuffer(result.stdout, dtype=np.float32)
        self.duration = len(self.audio_data) / 44100.0

    def _compute_band_energies(self):
        sample_rate = 44100
        window_size = 4096
        hop = int(sample_rate / self.fps)

        self.n_bands = 32
        freq_bins = np.fft.rfftfreq(window_size, 1 / sample_rate)
        band_edges = np.logspace(np.log10(25), np.log10(sample_rate / 2 - 1), self.n_bands + 1)

        band_energies = []
        for start in range(0, len(self.audio_data) - window_size, hop):
            window = self.audio_data[start:start + window_size] * np.hanning(window_size)
            fft = np.abs(np.fft.rfft(window))

            bands = np.zeros(self.n_bands, dtype=np.float32)
            for i in range(self.n_bands):
                mask = (freq_bins >= band_edges[i]) & (freq_bins < band_edges[i + 1])
                val = np.mean(fft[mask]) if np.any(mask) else 0
                bands[i] = float(val)

            max_val = np.max(bands)
            if max_val > 1e-10:
                bands = bands / max_val

            bands = np.power(bands, 0.6)
            band_energies.append(bands)

        self.band_energies = np.array(band_energies, dtype=np.float32) if band_energies else np.zeros((1, self.n_bands), dtype=np.float32)

    def _get_bands(self, t):
        idx = int(t * self.fps)
        idx = max(0, min(idx, len(self.band_energies) - 1))
        bands = self.band_energies[idx].copy()

        bands = self._smoothed_bands * 0.45 + bands * 0.55
        self._smoothed_bands = bands.copy()
        return bands

    def _load_artwork(self):
        art = Image.open(self.artwork_path).convert('RGBA')
        self._art_size = int(500 * (self.width / 1920))

        size = self._art_size
        art = art.resize((size, size), Image.LANCZOS)

        mask = Image.new('L', (size, size), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse([(2, 2), (size - 2, size - 2)], fill=255)

        result = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        result.paste(art, (0, 0), mask)
        self.artwork = result

    def _init_particles(self):
        n = int(80 * (self.width / 1920))
        self.particles = []
        for _ in range(n):
            self.particles.append({
                'x': random.uniform(0, self.width),
                'y': random.uniform(0, self.height),
                'vx': random.uniform(-0.4, 0.4),
                'vy': random.uniform(-0.4, 0.4),
                'size': random.uniform(2, 6),
                'alpha': random.uniform(0.08, 0.25),
                'color': random.choice(self.colors)
            })

    def _render_frame(self, t):
        img = Image.new('RGBA', (self.width, self.height), (8, 8, 20))
        bands = self._get_bands(t)
        energy = float(np.mean(bands[:20]))
        bass = float(np.mean(bands[:4]))

        img = self._draw_background(img, t, bands, energy, bass)
        img = self._update_and_draw_particles(img, t, bands, energy, bass)
        img = self._draw_artwork(img, t, bands, energy, bass)
        img = self._draw_circular_visualizer(img, t, bands, energy, bass)
        img = self._draw_frequency_bars(img, t, bands, energy, bass)
        img = self._draw_text(img, t, bands, energy)

        return np.array(img.convert('RGB'))

    def _draw_background(self, img, t, bands, energy, bass):
        c = self.colors[0]
        base = Image.new('RGBA', (self.width, self.height), (8, 8, 20))
        draw = ImageDraw.Draw(base)

        for y in range(0, self.height, 3):
            ratio = y / self.height
            pulse = 1.0 + bass * 0.15
            r = max(0, min(255, int((5 + c[0] * 0.04 + ratio * 12) * pulse)))
            g = max(0, min(255, int((5 + c[1] * 0.04 + ratio * 10) * pulse)))
            b = max(0, min(255, int((12 + c[2] * 0.04 + ratio * 14) * pulse)))
            draw.line([(0, y), (self.width, y)], fill=(r, g, b))

        glow_alpha = int(15 + bass * 35)
        if glow_alpha > 0:
            glow = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
            gdraw = ImageDraw.Draw(glow)
            cx, cy = self.width // 2, self.height // 2
            radius = int(400 + bass * 200)
            gdraw.ellipse(
                [(cx - radius, cy - radius), (cx + radius, cy + radius)],
                fill=(*c, glow_alpha)
            )
            glow = glow.filter(ImageFilter.GaussianBlur(60))
            base = Image.alpha_composite(base, glow)

        img.paste(base, (0, 0), base)
        return img

    def _update_and_draw_particles(self, img, t, bands, energy, bass):
        for p in self.particles:
            p['x'] += p['vx'] + bass * 2.5
            p['y'] += p['vy'] + bass * 1.5

            if p['x'] < -20:
                p['x'] = self.width + 20
            if p['x'] > self.width + 20:
                p['x'] = -20
            if p['y'] < -20:
                p['y'] = self.height + 20
            if p['y'] > self.height + 20:
                p['y'] = -20

            size = p['size'] * (0.6 + bass * 2.5)
            alpha = int(p['alpha'] * 255 * (0.2 + energy * 0.8))

            layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
            ldraw = ImageDraw.Draw(layer)
            ldraw.ellipse(
                [(p['x'] - size, p['y'] - size), (p['x'] + size, p['y'] + size)],
                fill=(*p['color'], alpha)
            )
            if size > 3:
                layer = layer.filter(ImageFilter.GaussianBlur(2))

            img = Image.alpha_composite(img, layer)
        return img

    def _draw_artwork(self, img, t, bands, energy, bass):
        sz = self._art_size
        cx = self.width // 2
        cy = self.height // 2 - int(80 * (self.width / 1920))
        art_x = cx - sz // 2
        art_y = cy - sz // 2

        glow_size = int(20 + bass * 40)
        glow_rim = Image.new('RGBA', (sz + glow_size * 2, sz + glow_size * 2), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow_rim)
        ci = self.colors[1 % len(self.colors)]
        ga = int(50 + bass * 120)
        gdraw.ellipse(
            [(glow_size, glow_size), (sz + glow_size, sz + glow_size)],
            fill=(*ci, ga)
        )
        glow_rim = glow_rim.filter(ImageFilter.GaussianBlur(20))
        img.paste(glow_rim, (art_x - glow_size, art_y - glow_size), glow_rim)

        border = int(3 + bass * 5)
        ring = Image.new('RGBA', (sz + border * 2, sz + border * 2), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(ring)
        ci2 = self.colors[0]
        ra = int(80 + energy * 100)
        rdraw.ellipse(
            [(border // 2, border // 2), (sz + border * 2 - border // 2, sz + border * 2 - border // 2)],
            outline=(*ci2, ra), width=border
        )
        img.paste(ring, (art_x - border, art_y - border), ring)

        img.paste(self.artwork, (art_x, art_y), self.artwork)
        return img

    def _draw_circular_visualizer(self, img, t, bands, energy, bass):
        n_segments = 64
        cx = self.width // 2
        cy = self.height // 2 - int(80 * (self.width / 1920))
        base_radius = self._art_size // 2 + int(25 * (self.width / 1920))
        max_ext = int(50 * (self.width / 1920))

        layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        ldraw = ImageDraw.Draw(layer)

        for i in range(n_segments):
            bi = int(i * self.n_bands / n_segments)
            val = bands[bi] if bi < len(bands) else 0
            angle = (i / n_segments) * 2 * math.pi - math.pi / 2
            ext = val * max_ext

            r1 = base_radius
            r2 = base_radius + ext
            x1 = cx + r1 * math.cos(angle)
            y1 = cy + r1 * math.sin(angle)
            x2 = cx + r2 * math.cos(angle)
            y2 = cy + r2 * math.sin(angle)

            ci = self.colors[i % len(self.colors)]
            a = int(100 + val * 155)
            ldraw.line([(x1, y1), (x2, y2)], fill=(*ci, a), width=max(2, int(4 * (self.width / 1920))))

        img = Image.alpha_composite(img, layer)
        return img

    def _draw_frequency_bars(self, img, t, bands, energy, bass):
        n = len(bands)
        bar_w = max(8, int(28 * (self.width / 1920)))
        gap = max(3, int(6 * (self.width / 1920)))
        total = n * (bar_w + gap) - gap
        start_x = (self.width - total) // 2
        base_y = self.height - int(120 * (self.width / 1920))
        max_h = int(200 * (self.width / 1920))

        layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        ldraw = ImageDraw.Draw(layer)

        for i in range(n):
            x = start_x + i * (bar_w + gap)
            h = max(3, bands[i] * max_h)
            y = base_y - h

            ci = self.colors[i % len(self.colors)]
            a = int(160 + bands[i] * 95)

            if h > 8:
                ldraw.rectangle([(x, y + 6), (x + bar_w, base_y)], fill=(*ci, a))
                ldraw.ellipse([(x, y), (x + bar_w, y + 12)], fill=(*ci, a))
            else:
                ldraw.ellipse([(x, y), (x + bar_w, y + h)], fill=(*ci, a))

            glow_a = int(30 + bands[i] * 50)
            glow_top = min(y + 4, base_y - 1)
            ldraw.rectangle([(x - 2, glow_top), (x + bar_w + 2, base_y)], fill=(*ci, glow_a))

        img = Image.alpha_composite(img, layer)
        return img

    def _draw_text(self, img, t, bands, energy):
        cx = self.width // 2
        art_cy = self.height // 2 - int(80 * (self.width / 1920))
        title_y = art_cy + self._art_size // 2 + int(50 * (self.width / 1920))

        font_title = None
        font_artist = None

        font_paths = [
            "C:/Windows/Fonts/seguisb.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/Calibri.ttf"
        ]

        for fp in font_paths:
            try:
                font_title = ImageFont.truetype(fp, int(44 * (self.width / 1920)))
                font_artist = ImageFont.truetype(fp, int(24 * (self.width / 1920)))
                break
            except:
                continue

        if font_title is None:
            font_title = ImageFont.load_default()
            font_artist = font_title

        layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        ldraw = ImageDraw.Draw(layer)

        title_alpha = int(160 + energy * 95)
        shadow_offset = max(1, int(1.5 * (self.width / 1920)))

        for dx, dy in [(shadow_offset, shadow_offset), (-shadow_offset, shadow_offset),
                        (shadow_offset, -shadow_offset), (-shadow_offset, -shadow_offset)]:
            ldraw.text(
                (cx + dx, title_y + dy), self.song_name,
                fill=(0, 0, 0, title_alpha), font=font_title, anchor='mm'
            )

        ldraw.text(
            (cx, title_y), self.song_name,
            fill=(255, 255, 255, title_alpha), font=font_title, anchor='mm'
        )

        artist_y = title_y + int(38 * (self.width / 1920))
        artist_alpha = int(180 + energy * 60)
        ldraw.text(
            (cx, artist_y), self.artist_name,
            fill=(200, 200, 220, artist_alpha), font=font_artist, anchor='mm'
        )

        img = Image.alpha_composite(img, layer)
        return img

    def render(self, output_path, fps=30, quality='high'):
        self.fps = fps

        quality_map = {
            'draft': (848, 480),
            'medium': (1280, 720),
            'high': (1920, 1080)
        }

        if quality in quality_map:
            self.width, self.height = quality_map[quality]

        print(f"Resolution: {self.width}x{self.height}")
        print(f"Duration: {self.duration:.1f}s")
        print(f"FPS: {self.fps}")

        self._load_artwork()
        self._init_particles()
        self._smoothed_bands = np.zeros(self.n_bands, dtype=np.float32)

        n_frames = int(self.duration * self.fps)
        print(f"Rendering {n_frames} frames...")

        bitrate_map = {'draft': '2000k', 'medium': '4000k', 'high': '8000k'}

        writer = imageio.get_writer(
            output_path,
            fps=self.fps,
            codec='libx264',
            bitrate=bitrate_map.get(quality, '8000k'),
            pixelformat='yuv420p',
            audio_codec='aac',
            audio_path=self.audio_path,
        )

        log_interval = max(1, self.fps * 10)
        start_time = __import__('time').time()

        for fi in range(n_frames):
            t = fi / self.fps
            frame = self._render_frame(t)
            writer.append_data(frame)
            self._frame_count += 1

            if fi % log_interval == 0 or fi == n_frames - 1:
                elapsed = __import__('time').time() - start_time
                pct = (fi + 1) / n_frames * 100
                fps_r = (fi + 1) / elapsed if elapsed > 0 else 0
                eta = (n_frames - fi - 1) / fps_r if fps_r > 0 else 0
                print(f"  [{pct:5.1f}%] frame {fi + 1}/{n_frames} | "
                      f"{fps_r:.1f} fps | ETA {eta:.0f}s")

        writer.close()
        total = __import__('time').time() - start_time
        print(f"\nDone! Rendered {n_frames} frames in {total:.1f}s ({n_frames / total:.1f} fps)")
        print(f"Video saved to: {os.path.abspath(output_path)}")

"""Procedural Christmas animation. All positions use a 1024 × 576 stage."""

from functools import lru_cache
from pathlib import Path
from sys import platform

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from greeting import GreetingLayer

TAU = 2 * np.pi
END_TIME = 20.0
CENTER = 512
TREE_TOP = 91
TREE_BASE = 519


def ease(start, end, value):
    value = np.clip((value - start) / (end - start), 0, 1)
    return value * value * (3 - 2 * value)


def tree_radius(height, angle):
    # Each skirt gets wider toward its lower rim. Vary the adjoining tips
    # around the circumference so projections do not look like stacked discs.
    tiers = np.array([0, .109, .227, .353, .492, .645, .809, 1.006])
    shifted = height + np.sin(3 * angle + 10 * height) * .019
    tier = np.clip(np.searchsorted(tiers, shifted, side="right") - 1, 0, len(tiers) - 2)
    level = np.clip((shifted - tiers[tier]) / (tiers[tier + 1] - tiers[tier]), 0, 1)
    needles = .025 * np.sin(13 * angle + 37 * height) + .033 * np.sin(7 * angle + 62 * height)
    return 199 * (height + .014) ** .89 * (.69 + .31 * level ** .81 + needles), level


def spiral(progress):
    angle = .82 + TAU * 2.82 * progress
    reach = 316 * (1 - progress) ** 1.09
    return (
        CENTER - reach * np.sin(angle),
        548 - 443 * progress + 64 * (1 - progress) ** 1.8 * np.cos(angle),
    )


def heart_outline(angle):
    return (16 * np.sin(angle) ** 3,
            -(13 * np.cos(angle) - 5 * np.cos(2 * angle)
              - 2 * np.cos(3 * angle) - np.cos(4 * angle)))


@lru_cache(maxsize=12)
def coding_font(size):
    windows_fonts = Path("C:/Windows/Fonts")
    candidates = {
        "win32": (windows_fonts / "consola.ttf",),
        "darwin": (Path("/System/Library/Fonts/Menlo.ttc"),),
    }.get(platform, (Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),))
    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


class ChristmasScene:
    def __init__(self, config, width=1024, height=576, seed=1225, show_code=True):
        self.width, self.height = width, height
        self.sx, self.sy = width / 1024, height / 576
        self.accent = np.array(config.accent_rgb, dtype=np.float32)
        self.show_code = show_code
        self.greeting = GreetingLayer(config, width, height)
        self.energy = np.zeros(width * height, dtype=np.float32)
        self.bloom = np.zeros_like(self.energy)
        self.ice = np.zeros_like(self.energy)
        self.ribbon = np.zeros_like(self.energy)
        self.rng = np.random.default_rng(seed)
        self.background = self.make_background()
        self.haze_color = (self.accent / 255) * np.array([1, .81, .93], dtype=np.float32)
        self.ribbon_color = self.accent / 255
        self.make_particles()

    def make_background(self):
        y, x = np.ogrid[-1:1:complex(self.height), -1:1:complex(self.width)]
        vignette = np.exp(-2 * x ** 2 - 1.3 * y ** 2)
        floor = np.exp(-3 * x ** 2 - 16 * (y - 1) ** 2)
        return np.stack((3 + 3 * vignette + 4 * floor, 3 + 2 * vignette + floor,
                         6 + 4 * vignette + 2 * floor)).astype(np.float32)

    def make_particles(self):
        random = self.rng
        count = 89000
        self.tree_u = (random.random(count) ** .59).astype(np.float32)
        self.tree_angle = random.uniform(0, TAU, count).astype(np.float32)
        shell, self.tree_level = tree_radius(self.tree_u, self.tree_angle)
        inner = random.random(count)
        self.tree_r = (shell * (.20 + .83 * inner ** .37)
                       + random.normal(0, 2.0, count) * self.tree_u).astype(np.float32)
        self.tree_jitter = random.normal(0, 3.9, count).astype(np.float32)
        self.tree_phase = random.uniform(0, TAU, count).astype(np.float32)
        self.tree_glint = (.083 + 3.0 * random.random(count) ** 8).astype(np.float32)
        self.tree_speed = random.uniform(2.2, 6.4, count).astype(np.float32)
        self.tree_large = random.choice(count, 3450, replace=False)
        self.tree_flares = random.choice(count, 160, replace=False)

        count = 1220
        self.snow_x = random.uniform(-32, 1054, count)
        self.snow_y = random.uniform(-20, 602, count)
        self.snow_speed = random.uniform(6, 24, count)
        self.snow_phase = random.uniform(0, TAU, count)
        self.snow_lights = .23 + 1.91 * random.random(count) ** 2.7

        count = 15500
        self.floor_angle = random.uniform(0, TAU, count)
        self.floor_radius = 24 + random.random(count) ** 1.27 * 520
        self.floor_jitter = random.normal(0, 3, count)
        self.floor_lights = .027 + 1.28 * random.random(count) ** 9

        count = 33800
        self.dust_angle = random.uniform(0, TAU, count)
        self.dust_radius = .68 + random.normal(0, .25, count)
        self.dust_jitter = random.normal(0, 1, count)
        self.dust_lights = .13 + 1.6 * random.random(count) ** 5

        count = 18500
        self.ribbon_u = random.uniform(.015, .995, count)
        self.ribbon_noise = random.normal(0, 1, (3, count))
        self.ribbon_lights = .15 + 1.15 * random.random(count) ** 4

        count = 3050
        angle = random.uniform(0, TAU, count)
        self.heart_x, self.heart_y = heart_outline(angle)
        self.heart_fill = np.where(random.random(count) < .43,
                                   random.uniform(.25, .95, count), random.normal(.97, .062, count))
        self.heart_lights = .20 + 2.2 * random.random(count) ** 5
        self.heart_phase = random.uniform(0, TAU, count)

        self.trail_u = random.uniform(0, 1, 4400)
        self.trail_noise = random.normal(0, 1, (2, 4400))
        self.trail_lights = .10 + 2.55 * random.random(4400) ** 6

    def splat(self, x, y, strength, target=None):
        """Add subpixel particle energy to the light buffer."""
        target = self.energy if target is None else target
        x = np.asarray(x, dtype=np.float32) * self.sx
        y = np.asarray(y, dtype=np.float32) * self.sy
        ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
        visible = (ix >= 0) & (ix < self.width - 1) & (iy >= 0) & (iy < self.height - 1)
        index = iy[visible] * self.width + ix[visible]
        weight = np.broadcast_to(strength, x.shape)[visible]
        dx = x[visible] - ix[visible].astype(np.float32)
        dy = y[visible] - iy[visible].astype(np.float32)
        # A larger stage has more pixels per point of light.
        weight = weight * max(.58, self.sx ** 1.3)
        away, below = weight * (1 - dy), weight * dy
        indices = (index, index + 1, index + self.width, index + self.width + 1)
        intensities = (away * (1 - dx), away * dx, below * (1 - dx), below * dx)
        if len(index) > 9000:
            target += np.bincount(np.concatenate(indices), np.concatenate(intensities), minlength=target.size)
        else:
            for points, values in zip(indices, intensities):
                np.add.at(target, points, values.astype(np.float32, copy=False))

    def halo(self, x, y, rx, ry, strength):
        if strength <= 0:
            return
        ox, oy, rx, ry = x * self.sx, y * self.sy, rx * self.sx, ry * self.sy
        x0, x1 = max(0, int(ox - 3 * rx)), min(self.width, int(ox + 3 * rx + 1))
        y0, y1 = max(0, int(oy - 3 * ry)), min(self.height, int(oy + 3 * ry + 1))
        if x0 < x1 and y0 < y1:
            gx = ((np.arange(x0, x1) - ox) / rx) ** 2
            gy = ((np.arange(y0, y1) - oy) / ry) ** 2
            self.bloom.reshape(self.height, self.width)[y0:y1, x0:x1] += (
                strength * np.exp(-.5 * (gy[:, None] + gx[None, :])))

    def snow(self, t):
        density = .047 + .89 * ease(6.35, 8.35, t)
        x = (self.snow_x + 20 * np.sin(self.snow_phase + t * .21) + 1090) % 1090 - 30
        y = (self.snow_y + t * self.snow_speed + 25) % 620 - 25
        shimmer = .64 + .36 * np.sin(t * 2 + self.snow_phase)
        light = self.snow_lights * density * shimmer
        self.splat(x, y, light, self.ice)
        nearer = self.snow_lights > .80
        self.splat(x[nearer] + .65, y[nearer] + .78, light[nearer] * .62, self.ice)

    def comet(self, t):
        opening = float(ease(.32, .58, t) * (1 - ease(.72, 1.04, t)))
        self.halo(CENTER, 296, 26, 23, 1.17 * opening)
        self.halo(CENTER, 301, 79, 3, .51 * opening)
        if .56 <= t < 3.63:
            travel = float(ease(.83, 2.37, t))
            travel = min(1., travel * 1.10) - .21 * ease(2.29, 3.12, t)
            tail = np.linspace(0, travel, 1750)
            x, y = spiral(tail)
            fade = float(1 - ease(2.91, 3.63, t))
            brightness = (.32 + .51 * np.exp(-7 * (travel - tail))) * fade
            self.splat(x, y, brightness)
            age = travel - self.trail_u
            live = (age > 0) & (age < .24)
            ox, oy = spiral(self.trail_u[live])
            spread = .8 + age[live] * 38
            self.splat(ox + self.trail_noise[0, live] * spread,
                       oy + self.trail_noise[1, live] * spread + age[live] * 75,
                       1.72 * self.trail_lights[live] * np.exp(-age[live] * 11) * fade)
            lx, ly = spiral(travel)
            lx = CENTER + (lx - CENTER) * ease(.63, 1.11, t)
            ly = 313 + (ly - 313) * ease(.63, 1.11, t)
            flash = fade * ease(.55, .84, t) * (1 - .68 * ease(2.72, 3.38, t))
            self.halo(lx, ly, 5.6, 5.7, 5.6 * flash)
            self.halo(lx, ly, 13, 14, 2.35 * flash)
            self.halo(lx, ly, 26, 24, .76 * flash)
            self.halo(lx, ly, 84, 2.4, .52 * flash)

    def rising_dust(self, t):
        hot = float(ease(2.91, 3.46, t) * (1 - ease(4.65, 5.63, t)))
        if hot <= 0:
            return
        spread = ease(2.90, 3.62, t)
        gather = ease(3.73, 4.71, t)
        lift = ease(4.50, 5.52, t)
        angle = self.dust_angle + 2.0 * spread + 2.7 * gather
        radius = self.dust_radius * (92 + 423 * spread - 315 * gather - 163 * lift)
        extent = .19 - .059 * gather + .3 * lift
        x = CENTER + radius * np.sin(angle) + self.dust_jitter * (5 + 13 * lift)
        y = (463 - 146 * gather - 36 * lift + extent * radius * np.cos(angle)
             + self.dust_jitter * (10 + 25 * lift))
        wave = np.cos(4 * angle + self.dust_radius * 7)
        self.splat(x, y, hot * 2.63 * self.dust_lights * (.77 + .44 * wave))
        self.halo(CENTER, 443 - 127 * gather - 36 * lift,
                  115 + 190 * spread - 180 * gather, 25 + 9 * lift, hot * .39)
        self.halo(CENTER, 440 - 127 * gather - 36 * lift,
                  45 + 116 * spread - 82 * gather, 12, hot * .31)

    def tree(self, t):
        if t < 4.86:
            return
        u = self.tree_u
        angle = self.tree_angle + t * .124 + .17 * np.sin(t * .37 + u * 4)
        breeze = ease(15.1, 19.5, t)
        x = (CENTER + self.tree_r * np.sin(angle) - breeze * 18 * u * (1 - u)
             + self.tree_jitter * .36 * np.sin(t * 1.8 + self.tree_phase))
        depth = np.cos(angle)
        y = (TREE_TOP + (TREE_BASE - TREE_TOP) * u + self.tree_r * depth * .125
             + self.tree_jitter * (.45 + u * .55))
        lit = 1 - ease(.05, .25, (6.99 - t) * .61 - u)
        shape = ease(4.86, 5.83, t)
        lit = lit * ease(5.64, 6.09, t)
        twinkle = (.59 + .41 * np.sin(self.tree_phase + t * self.tree_speed)) ** 1.55
        branch = .67 + .62 * self.tree_level ** 2.4
        beam = .81 + .19 * np.sin((angle - 4 * u) * 2 + t * .21)
        sparkle_wave = .87 + .20 * np.cos((1.7 * angle - 16 * u) % TAU)
        light = self.tree_glint * branch * (lit * 1.42 + shape * .105) * sparkle_wave * (
            .58 + .50 * twinkle) * (.88 + .22 * depth) * beam
        self.splat(x, y, light)
        larger = self.tree_large
        self.splat(x[larger] + .73, y[larger] + .63, light[larger] * .49)
        flare = self.tree_flares
        glints = light[flare] * np.maximum(0, (twinkle[flare] - .72) * 4)
        for dx, dy, alpha in ((-1.5, 0, .49), (1.5, 0, .49), (0, -1.5, .41), (0, 1.5, .41)):
            self.splat(x[flare] + dx, y[flare] + dy, glints * alpha)

        marking = float(ease(4.93, 5.80, t) * (1 - ease(6.07, 7.24, t)))
        if marking > 0:
            thread = np.linspace(0, 1, 4200)
            angle = thread * TAU * 34 - t * 2
            radius = 177 * thread
            self.splat(CENTER + radius * np.sin(angle),
                       TREE_TOP + 422 * thread + radius * np.cos(angle) * .15,
                       marking * (.05 + .12 * np.maximum(0, np.cos(angle))))

    def garland(self, t):
        reveal = float(ease(8.35, 10.52, t))
        if reveal <= 0:
            return
        q = self.ribbon_u
        visible = q <= reveal
        q = q[visible]
        u = 1 - q
        angle = -1.8 + TAU * 4.66 * q + .19 * np.sin(.84 * t) + .075 * (t - 10)
        radius = (172 * (u + .015) ** .86) * (1 + .026 * np.sin(27 * q + t))
        depth = np.cos(angle)
        x = CENTER + radius * np.sin(angle)
        y = 511 - 421 * q + .135 * radius * depth
        front = ease(-.61, .51, depth)
        jitter = self.ribbon_noise[:, visible]
        light = ((.07 + front * 1.08) * self.ribbon_lights[visible]
                 * (.81 + .19 * np.sin(t * 3 + jitter[2] * 2)) * (.31 + .79 * u ** .59))
        head = np.exp(-75 * np.maximum(0, reveal - q)) * (1 - ease(10.1, 10.55, t))
        self.splat(x + jitter[0] * (1.6 + 3.7 * u), y + jitter[1] * (1.9 + 4.5 * u),
                   light * (.98 + .42 * head), self.ribbon)
        self.splat(x + jitter[0] * (1.7 + 5.1 * u), y + jitter[1] * (1.3 + 3.8 * u),
                   light * .31, self.ribbon)
        if head.size:
            tip = int(np.argmin(np.abs(q - reveal)))
            self.halo(x[tip], y[tip], 10, 9, .58 * float(head[tip]))

    def tree_heart(self, t):
        amount = float(ease(9.98, 10.93, t))
        if amount <= 0:
            return
        pulse = .985 + .024 * np.sin((t - 11) * 3.1)
        width = 1.80 * pulse * (.78 + .22 * amount)
        height = 1.63 * pulse * (.78 + .22 * amount)
        x = CENTER + self.heart_x * self.heart_fill * width
        y = 60 + self.heart_y * self.heart_fill * height
        self.splat(x, y, amount * .67 * self.heart_lights * (1 + .6 * np.sin(self.heart_phase + t * 4)))
        self.halo(CENTER, 57, 14, 10, .115 * amount)

    def floor(self, t):
        level = float(ease(5.4, 7.3, t))
        if level <= 0:
            return
        angle = self.floor_angle + t * .09
        radius = self.floor_radius
        x = CENTER + radius * np.sin(angle)
        y = 542 + .17 * radius * np.cos(angle) + self.floor_jitter
        self.splat(x, y, self.floor_lights * level * (1 - .63 * radius / 540))
        self.halo(CENTER, 541, 49, 8, .93 * level)
        self.halo(CENTER, 541, 143, 13, .22 * level)
        self.halo(CENTER, 533, 13, 8, 1.7 * level)

    def make_light(self):
        sharp = self.energy.reshape(self.height, self.width)
        glow = self.bloom.reshape(self.height, self.width)
        wrapped = self.ribbon.reshape(self.height, self.width)
        light_map = Image.fromarray(np.clip(sharp * 75 + wrapped * 116, 0, 255).astype(np.uint8))
        small_glow = light_map.filter(ImageFilter.GaussianBlur(max(.75, self.sx * 1.55)))
        downsampled = light_map.resize((max(1, self.width // 4), max(1, self.height // 4)),
                                       Image.Resampling.BILINEAR)
        wide_glow = downsampled.filter(ImageFilter.GaussianBlur(self.sx * 1.65)).resize(
            (self.width, self.height), Image.Resampling.BILINEAR)
        fog = np.asarray(small_glow, dtype=np.float32) * 1.06 + np.asarray(wide_glow, dtype=np.float32) * 1.51
        fog += 124 * (glow / (1 + glow * .45))
        eyes = 244 * sharp / (1 + sharp * .90)
        warm_eyes = eyes * np.maximum(0, .42 - sharp * .32)
        ribbon = 209 * wrapped / (1 + wrapped)
        ice = self.ice.reshape(self.height, self.width)
        snow = 197 * ice / (1 + .83 * ice)
        white = eyes + snow
        rgb = np.empty((self.height, self.width, 3), dtype=np.uint8)
        for channel in range(3):
            value = (self.background[channel] + fog * self.haze_color[channel]
                     + white - warm_eyes * (1 - self.ribbon_color[channel])
                     + ribbon * self.ribbon_color[channel])
            rgb[:, :, channel] = np.minimum(value, 255)
        return Image.fromarray(rgb)

    def gift(self, frame, t):
        opening = float(ease(.26, .62, t))
        fade = float(1 - ease(.78, 1.17, t))
        on_floor = float(ease(5.85, 6.9, t))
        if fade > 0:
            draw_gift(frame, self.sx, self.sy, CENTER, 340, 1.0, opening, fade, self.accent)
        if on_floor > 0:
            draw_gift(frame, self.sx, self.sy, CENTER, 567, .44, 0, .92 * on_floor, self.accent)

    def code(self, frame, t):
        lines = [
            (-1.50, "# Christmas Eve"),
            (-1.00, "tree = Pine()"),
            (-.40, ""),
            (.16, "light = gift.open()"),
            (1.11, "light.spiral()"),
            (2.71, "dust = light.scatter()"),
            (3.72, "dust.gather()"),
            (4.63, ""),
            (5.04, "tree.form_from(dust)"),
            (7.61, ""),
            (8.27, "dust.trace(ribbon)"),
            (9.79, "tree.top = heart(dust)"),
            (11.12, "write(greeting)"),
        ]
        draw = ImageDraw.Draw(frame, "RGBA")
        sx, sy = self.sx, self.sy
        font = coding_font(max(7, round(11.8 * sy)))
        draw.text((24 * sx, 40 * sy), "noel.py", font=font, fill=(199, 181, 190, 177))
        draw.line((24 * sx, 63 * sy, 225 * sx, 63 * sy), fill=(173, 138, 156, 56))
        last = max(i for i, (start, _) in enumerate(lines) if t >= start)
        for i, (start, content) in enumerate(lines[:last + 1]):
            y = (78 + i * 19) * sy
            number = str(i + 1)
            draw.text((24 * sx, y), number.rjust(2), font=font, fill=(177, 151, 161, 100))
            visible = content[:max(0, int((t - start) * 45))]
            color = (191, 157, 172, 154) if i == 0 else (212, 190, 199, 186)
            draw.text((47 * sx, y), visible, font=font, fill=color)
            if i == last and int(max(0, t - start) * 2.7) % 2 == 0:
                cursor = 48 * sx + draw.textlength(visible, font=font)
                draw.line((cursor, y + 2 * sy, cursor, y + 13 * sy), fill=(255, 191, 216, 185))
                draw.line((22 * sx, y + sy, 22 * sx, y + 14 * sy), fill=(244, 165, 198, 155))

    def render(self, t):
        t = max(0, float(t))
        self.energy.fill(0)
        self.bloom.fill(0)
        self.ice.fill(0)
        self.ribbon.fill(0)
        self.snow(t)
        self.floor(t)
        self.comet(t)
        self.rising_dust(t)
        self.tree(t)
        self.garland(t)
        self.tree_heart(t)
        frame = self.make_light()
        self.gift(frame, t)
        if self.show_code:
            self.code(frame, t)
        if t >= 11.2:
            overlay = self.greeting.render(t)
            frame.paste(overlay, mask=overlay.getchannel("A"))
        return frame


def draw_gift(frame, sx, sy, x, y, scale, opening, opacity, accent):
    """Draw an isometric present with a lifting lid and curved satin bow."""
    image = gift_tile(round(opening * 100), tuple(int(channel) for channel in accent))
    target = (max(1, round(image.width * sx * scale / 3)), max(1, round(image.height * sy * scale / 3)))
    image = image.resize(target, Image.Resampling.LANCZOS)
    alpha = image.getchannel("A")
    if opacity < 1:
        alpha = alpha.point(lambda value: round(value * opacity))
    frame.paste(image, (round(x * sx - 47 * sx * scale), round(y * sy - 113 * sy * scale)), alpha)


@lru_cache(maxsize=72)
def gift_tile(opening, accent):
    image = Image.new("RGBA", (282, 345))
    draw = ImageDraw.Draw(image)
    lift = -26 * opening / 100

    def polygon(coords, color):
        draw.polygon([(round((47 + x) * 3), round((113 + y) * 3)) for x, y in coords], fill=color)

    def line(coords, color, width):
        draw.line([(round((47 + x) * 3), round((113 + y) * 3)) for x, y in coords],
                  fill=color, width=round(width * 3), joint="curve")

    dark = tuple(int(value * factor) for value, factor in zip(accent, (.52, .45, .48)))
    satin = tuple(int(value * .87) for value in accent)
    polygon([(-38, -45), (2, -54), (38, -45), (0, -33)], (153, 113, 126))
    polygon([(-38, -45), (0, -33), (0, 0), (-37, -9)], (148, 122, 131))
    polygon([(0, -33), (38, -45), (37, -11), (0, 0)], (190, 161, 168))
    polygon([(-23, -40), (-15, -38), (-15, -4), (-23, -6)], dark)
    polygon([(14, -38), (23, -41), (23, -7), (14, -4)], satin)
    polygon([(-41, -51 + lift), (0, -62 + lift), (41, -51 + lift), (0, -39 + lift)], (243, 217, 225))
    polygon([(-41, -51 + lift), (0, -39 + lift), (0, -31 + lift), (-40, -42 + lift)], (178, 142, 156))
    polygon([(0, -39 + lift), (41, -51 + lift), (40, -42 + lift), (0, -31 + lift)], (220, 187, 201))
    polygon([(-25, -55 + lift), (-17, -57 + lift), (23, -46 + lift), (15, -43 + lift)], satin)
    polygon([(16, -58 + lift), (24, -55 + lift), (-15, -43 + lift), (-23, -46 + lift)], accent)
    for sign in (-1, 1):
        q = np.linspace(0, 1, 35)
        bx = sign * 24 * np.sin(np.pi * q) * (.91 + .29 * q)
        by = -51 + lift - np.sin(np.pi * q) * (10 + 15 * np.sin(np.pi * q / 1.23))
        line(list(zip(bx, by)), dark, 5.1)
        line(list(zip(bx, by - 1.1)), accent, 3.6)
        line([(0, -52 + lift), (sign * 11, -48 + lift), (sign * 19, -51 + lift)], satin, 2.3)
    return image

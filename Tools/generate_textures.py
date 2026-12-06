#!/usr/bin/env python3
"""Generate AAA anime character textures and vibrant neon signage textures for GirlShooter."""

import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHINO_TEX = os.path.join(ROOT, "Assets", "Characters", "Shino", "Shino.Textures")
VESPER_TEX = os.path.join(ROOT, "Assets", "Characters", "Vesper", "Textures")
NEON_DIR = os.path.join(ROOT, "Assets", "Env", "Harbor", "NeonArt")

os.makedirs(VESPER_TEX, exist_ok=True)
os.makedirs(NEON_DIR, exist_ok=True)


def load_cjk_font(size):
    candidates = [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        os.path.join(ROOT, "Assets", "Env", "Harbor", "Operation", "Harbor Title.ttf"),
        os.path.join(ROOT, "Assets", "Env", "Harbor", "Operation", "Harbor Interface.ttf"),
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_display_font(size):
    candidates = [
        os.path.join(ROOT, "Assets", "Env", "Harbor", "Operation", "BarlowCondensed-Bold.ttf"),
        "/System/Library/Fonts/Avenir Next.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_vesper_face_sdf():
    """Generate 1024x1024 HoYoverse-style symmetric Face SDF threshold map aligned to Shino face UV."""
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = xx / size
    ny = yy / size

    # Sculpted directional cheek & jawline sweep: high on left side (nx<0.5), crisp wrap across midline
    dx = (nx - 0.50) / 0.40
    base_sweep = 0.50 - 0.40 * np.clip(dx, -1.12, 1.12)

    # Refined MiHoYo nose-bridge & philtrum contour along nx = 0.50 (ny = 0.53..0.69)
    nose_dy = np.clip((ny - 0.52) / 0.16, 0.0, 1.0)
    nose_w = 0.013 + 0.042 * nose_dy
    nose_ridge = np.exp(-((nx - 0.495) / nose_w) ** 2) * np.exp(-((ny - 0.625) / 0.082) ** 2)

    # Cheekbone / under-eye orbital softness + clean chin contour
    cheek_lobe = np.exp(-(((nx - 0.34) / 0.13) ** 2 + ((ny - 0.63) / 0.105) ** 2)) * 0.095
    far_cheek_cut = np.exp(-(((nx - 0.66) / 0.13) ** 2 + ((ny - 0.63) / 0.105) ** 2)) * 0.085
    jaw_contour = np.exp(-(((nx - 0.50) / 0.18) ** 2 + ((ny - 0.80) / 0.06) ** 2)) * 0.05

    # Forehead smooth dome
    forehead_smooth = np.exp(-((ny - 0.36) / 0.16) ** 2)
    sdf = base_sweep + nose_ridge * 0.15 + cheek_lobe - far_cheek_cut + jaw_contour
    sdf = sdf * (1.0 - forehead_smooth * 0.16) + (0.52 - 0.24 * dx) * (forehead_smooth * 0.16)

    # Ears (top corners) stay shaded slightly deeper
    ear_mask = (ny < 0.23) & ((nx < 0.24) | (nx > 0.76))
    sdf = np.where(ear_mask, 0.26, np.clip(sdf, 0.04, 0.96))

    img = Image.fromarray(np.rint(sdf * 255.0).astype(np.uint8), "L")
    img = img.filter(ImageFilter.GaussianBlur(radius=2.8))
    img.convert("RGB").save(os.path.join(VESPER_TEX, "Vesper_FaceSDF.png"), optimize=True)


def make_vesper_toon_ramp():
    """Generate 256x16 4-row HoYoverse stylized Toon Ramp LUT (Skin, Hair, Cloth, Metal/Leather)."""
    w, h = 256, 16
    ramp = np.zeros((h, w, 3), dtype=np.float32)
    t = np.linspace(0.0, 1.0, w, dtype=np.float32)[:, None]  # 0=deep shadow, 1=direct sunlit

    def smooth_ramp(c_shad, c_mid, c_lit, mid_pos=0.45):
        s0 = np.clip(t / mid_pos, 0.0, 1.0)
        s0 = s0 * s0 * (3.0 - 2.0 * s0)
        s1 = np.clip((t - mid_pos) / (1.0 - mid_pos), 0.0, 1.0)
        s1 = s1 * s1 * (3.0 - 2.0 * s1)
        out = np.where(t < mid_pos, c_shad * (1.0 - s0) + c_mid * s0, c_mid * (1.0 - s1) + c_lit * s1)
        return out

    # Row 0 (top 4 rows, UV v = 0.875): Skin (luminous warm rosy-peach anime cel shadow -> peach SSS -> bright ivory)
    ramp[0:4, :, :] = smooth_ramp(
        np.array([0.84, 0.68, 0.70]),
        np.array([0.99, 0.78, 0.72]),
        np.array([1.00, 0.99, 0.97]),
        mid_pos=0.45,
    )
    # Row 1 (rows 4..8, UV v = 0.625): Luminous Twilight-Indigo Hair (rich indigo shadow -> cool twilight mid -> bright)
    ramp[4:8, :, :] = smooth_ramp(
        np.array([0.46, 0.50, 0.74]),
        np.array([0.78, 0.82, 0.96]),
        np.array([1.00, 0.99, 0.98]),
        mid_pos=0.42,
    )
    # Row 2 (rows 8..12, UV v = 0.375): Technical Cloth / Skirt (rich cool slate-indigo shadow -> grounded mid -> sunlit)
    ramp[8:12, :, :] = smooth_ramp(
        np.array([0.34, 0.40, 0.56]),
        np.array([0.70, 0.74, 0.84]),
        np.array([1.00, 0.99, 0.96]),
        mid_pos=0.44,
    )
    # Row 3 (rows 12..16, UV v = 0.125): Leather & Anodized Metal (deep cool shadow -> sharp mid -> bright highlight)
    ramp[12:16, :, :] = smooth_ramp(
        np.array([0.24, 0.28, 0.40]),
        np.array([0.64, 0.68, 0.78]),
        np.array([1.04, 1.02, 0.98]),
        mid_pos=0.40,
    )

    Image.fromarray(np.rint(np.clip(ramp, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB").save(
        os.path.join(VESPER_TEX, "Vesper_ToonRamp.png"), optimize=True
    )


def make_vesper_face():
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_Face_00.png")).convert("RGBA")
    src = src.resize((2048, 2048), Image.Resampling.LANCZOS)
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    # Bright clean luminous warm-ivory anime skin base (no dim purple-grey cast)
    arr[..., :3] = np.clip(arr[..., :3] * 0.94 + np.array([0.99, 0.90, 0.85]) * 0.06, 0.0, 1.0)
    nose_patch = np.exp(-(((nx - 0.50) / 0.032) ** 2 + ((ny - 0.658) / 0.038) ** 2))
    clean_skin = np.array([0.985, 0.885, 0.840], dtype=np.float32)
    arr[..., :3] = arr[..., :3] * (1.0 - nose_patch[..., None] * 0.94) + clean_skin * (nose_patch[..., None] * 0.94)

    # Delicate visible ZZZ anime nose: crisp angled ink contour, warm cast triangle, and bright tip highlight
    nose_ridge_dx = (nx - (0.5015 - (ny - 0.662) * 0.18)) / 0.0017
    nose_ridge_dy = (ny - 0.662) / 0.0085
    nose_stroke = np.exp(-(nose_ridge_dx * nose_ridge_dx + nose_ridge_dy * nose_ridge_dy) * 1.45)
    arr[..., :3] = arr[..., :3] * (1.0 - nose_stroke[..., None] * 0.34) + np.array([0.56, 0.30, 0.28]) * (nose_stroke[..., None] * 0.34)

    nose_cast = np.exp(-(((nx - 0.5055) / 0.0046) ** 2 + ((ny - 0.667) / 0.0065) ** 2))
    arr[..., :3] = arr[..., :3] * (1.0 - nose_cast[..., None] * 0.28) + np.array([0.84, 0.55, 0.52]) * (nose_cast[..., None] * 0.28)

    nose_tip_hi = np.exp(-(((nx - 0.4955) / 0.0038) ** 2 + ((ny - 0.654) / 0.0042) ** 2))
    arr[..., :3] = np.clip(arr[..., :3] + np.array([0.09, 0.075, 0.065]) * nose_tip_hi[..., None], 0, 1)

    # Crisp delicate double-eyelid crease + subtle outer lid warmth (youthful ZZZ anime finish)
    for ex_c, side_s in ((0.346, -1.0), (0.654, 1.0)):
        u_eye = (nx - ex_c) / 0.072
        arch_y = 0.476 + 0.011 * (u_eye * u_eye) - 0.003 * (u_eye * side_s)
        crease = np.exp(-((ny - arch_y) / 0.0017) ** 2) * np.clip(1.0 - (u_eye * u_eye) * 1.15, 0.0, 1.0)
        arr[..., :3] = arr[..., :3] * (1.0 - crease[..., None] * 0.22) + np.array([0.56, 0.34, 0.36]) * (crease[..., None] * 0.22)

        # Delicate under-eye aegyo-sal (卧蚕) crescent highlight + soft orbital contour
        aegyo_y = 0.608 - 0.005 * (u_eye * u_eye)
        aegyo_hi = np.exp(-((ny - aegyo_y) / 0.0034) ** 2) * np.clip(1.0 - (u_eye * u_eye) * 1.45, 0.0, 1.0)
        arr[..., :3] = np.clip(arr[..., :3] + np.array([0.055, 0.045, 0.040]) * aegyo_hi[..., None], 0, 1)
        aegyo_sh = np.exp(-((ny - (aegyo_y + 0.0075)) / 0.0028) ** 2) * np.clip(1.0 - (u_eye * u_eye) * 1.65, 0.0, 1.0)
        arr[..., :3] = arr[..., :3] * (1.0 - aegyo_sh[..., None] * 0.14) + np.array([0.88, 0.62, 0.60]) * (aegyo_sh[..., None] * 0.14)

    # Refined cupid's-bow coral-peach glossy anime lips + soft under-lip dimple shadow
    lip_dx = (nx - 0.50) / 0.043
    cupid_arch = 0.746 + 0.0018 * np.cos(lip_dx * math.pi * 1.5) * np.clip(1.0 - np.abs(lip_dx), 0.0, 1.0)
    lip_dy = (ny - cupid_arch) / 0.0125
    lip_mask = np.exp(-(lip_dx * lip_dx + lip_dy * lip_dy) * 1.65)
    lip_color = np.array([0.93, 0.52, 0.54], dtype=np.float32)
    arr[..., :3] = arr[..., :3] * (1.0 - lip_mask[..., None] * 0.52) + lip_color * (lip_mask[..., None] * 0.52)
    part_line = np.exp(-(((nx - 0.50) / 0.032) ** 2 + ((ny - 0.746) / 0.0017) ** 2) * 2.5)
    arr[..., :3] *= (1.0 - part_line[..., None] * 0.28)
    lip_gloss = np.exp(-(((nx - 0.494) / 0.015) ** 2 + ((ny - 0.754) / 0.0034) ** 2) * 2.2)
    arr[..., :3] = np.clip(arr[..., :3] + np.array([0.14, 0.12, 0.11]) * lip_gloss[..., None], 0, 1)
    under_lip = np.exp(-(((nx - 0.50) / 0.024) ** 2 + ((ny - 0.766) / 0.0042) ** 2) * 1.9)
    arr[..., :3] = arr[..., :3] * (1.0 - under_lip[..., None] * 0.16) + np.array([0.84, 0.62, 0.60]) * (under_lip[..., None] * 0.16)

    # Cute warm peach-pink cheek blush + tiny ZZZ anime cheek-apple specular dots
    for cx in (0.33, 0.67):
        bdx = (nx - cx) / 0.078
        bdy = (ny - 0.654) / 0.034
        blush = np.exp(-(bdx * bdx + bdy * bdy) * 1.30)
        blush_col = np.array([0.99, 0.64, 0.63], dtype=np.float32)
        arr[..., :3] = arr[..., :3] * (1.0 - blush[..., None] * 0.30) + blush_col * (blush[..., None] * 0.30)
        udx = (nx - cx) / 0.055
        udy = (ny - 0.618) / 0.018
        under_eye = np.exp(-(udx * udx + udy * udy) * 1.6)
        arr[..., :3] = arr[..., :3] * (1.0 - under_eye[..., None] * 0.10) + np.array([0.97, 0.74, 0.72]) * (under_eye[..., None] * 0.10)
        cheek_dot_hi = np.exp(-(((nx - (cx - 0.012)) / 0.0065) ** 2 + ((ny - 0.645) / 0.0038) ** 2))
        arr[..., :3] = np.clip(arr[..., :3] + np.array([0.075, 0.065, 0.055]) * cheek_dot_hi[..., None], 0, 1)

    # Subtle warm-coral ear hollow tint (top left & top right corners of face UV)
    for ex in (0.10, 0.90):
        ear_tint = np.exp(-(((nx - ex) / 0.07) ** 2 + ((ny - 0.08) / 0.06) ** 2))
        arr[..., :3] = arr[..., :3] * (1.0 - ear_tint[..., None] * 0.16) + np.array([0.92, 0.62, 0.58]) * (ear_tint[..., None] * 0.16)

    # Signature beauty tear-mole under left eye
    mdx = (nx - 0.342) / 0.0034
    mdy = (ny - 0.630) / 0.0034
    mole = np.exp(-(mdx * mdx + mdy * mdy) * 2.8)
    arr[..., :3] *= (1.0 - mole[..., None] * 0.76)

    # Soft cool-lavender forehead hairline / bangs AO shadow (HoYoverse front-hair depth)
    forehead_mask = np.clip((0.46 - ny) / 0.14, 0.0, 1.0) * np.exp(-((nx - 0.50) / 0.28) ** 2)
    bang_tint = np.array([0.80, 0.81, 0.93], dtype=np.float32)
    arr[..., :3] = arr[..., :3] * (1.0 - forehead_mask[..., None] * 0.26) + arr[..., :3] * bang_tint * (forehead_mask[..., None] * 0.26)

    out = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(VESPER_TEX, "Vesper_Face.png"), optimize=True)


def make_vesper_eye_iris():
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_EyeIris_00.png")).convert("RGBA")
    src = src.resize((1024, 1024), Image.Resampling.LANCZOS)
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    lum = arr[..., :3].mean(axis=-1)
    iris_mask = np.clip((0.97 - lum) * 12.0, 0.0, 1.0)

    # Luminous sparkling ZZZ molten-amber / honey-gold anime jewel iris (bright & soulful!)
    t = np.clip((ny - 0.22) / 0.54, 0.0, 1.0)
    top_col = np.array([0.18, 0.12, 0.30], dtype=np.float32)
    mid_col = np.array([0.96, 0.56, 0.14], dtype=np.float32)
    bot_col = np.array([1.00, 0.91, 0.44], dtype=np.float32)

    grad = np.where(
        t[..., None] < 0.40,
        top_col * (1.0 - t[..., None] / 0.40) + mid_col * (t[..., None] / 0.40),
        mid_col * (1.0 - (t[..., None] - 0.40) / 0.60) + bot_col * ((t[..., None] - 0.40) / 0.60),
    )

    detail = np.clip(lum * 1.10 + 0.26, 0.32, 1.12)[..., None]
    painted = np.clip(grad * detail * 1.28, 0.0, 1.0)

    for cx_norm in (0.250, 0.745):
        dx = (nx - cx_norm) / 0.085
        dy = (ny - 0.52) / 0.22
        r = np.sqrt(dx * dx + dy * dy)
        angle = np.arctan2(dy, dx)

        # Restrict top violet-indigo lid shadow to top ~26% so golden iris shines brightly
        lid_shadow = 1.0 - 0.44 * np.clip((0.40 - ny) / 0.14, 0.0, 1.0)
        painted *= lid_shadow[..., None]

        facets = 0.95 + 0.07 * np.sin(angle * 17.0 + r * 6.0) * np.cos(angle * 11.0 - r * 4.0) * np.clip(r * 1.5, 0.0, 1.0)
        painted *= facets[..., None]

        limbal = np.exp(-((r - 0.92) ** 2) / 0.008)
        painted = painted * (1.0 - limbal[..., None] * 0.72) + np.array([0.10, 0.08, 0.22]) * (limbal[..., None] * 0.72)

        pupil = np.exp(-((dx / 0.31) ** 2 + ((ny - 0.49) / 0.088) ** 2) * 3.8)
        inner_rim = np.exp(-((r - 0.32) ** 2) / 0.005)
        painted = painted * (1.0 - pupil[..., None] * 0.92) + np.array([1.0, 0.72, 0.26]) * (inner_rim[..., None] * 0.38)

        # Bright luminous golden lower-crescent bounce arc
        glow_arc = np.exp(-((r - 0.56) ** 2) / 0.018) * np.clip((ny - 0.53) * 5.2, 0.0, 1.0)
        painted += np.array([1.00, 0.94, 0.68], dtype=np.float32) * glow_arc[..., None] * 0.78

        # Large super-crisp pure-white anime catchlights (upper-left oval/crystal + lower-right spark + tiny star glint)
        catch_big = np.exp(-(((dx + 0.32) / 0.24) ** 2 + ((ny - 0.38) / 0.056) ** 2) * 3.2)
        catch_tiny = np.exp(-(((dx - 0.34) / 0.13) ** 2 + ((ny - 0.62) / 0.036) ** 2) * 3.5)
        catch_star = np.exp(-(((dx + 0.08) / 0.09) ** 2 + ((ny - 0.66) / 0.024) ** 2) * 4.0)
        painted += (
            np.clip(catch_big[..., None] * 1.25, 0.0, 1.0)
            + np.clip(catch_tiny[..., None] * 1.05, 0.0, 1.0)
            + np.array([0.65, 0.94, 1.00], dtype=np.float32) * catch_star[..., None] * 0.45
        )

    arr[..., :3] = arr[..., :3] * (1.0 - iris_mask[..., None]) + np.clip(painted, 0, 1) * iris_mask[..., None]
    out = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(VESPER_TEX, "Vesper_EyeIris.png"), optimize=True)


def make_vesper_face_eyeline():
    """Paint bold, sleek dark midnight-indigo winged cat-eye eyeliner aligned 1:1 to Shino FaceEyeline UV."""
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_FaceEyeline_00.png")).convert("RGBA")
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    # Distance from horizontal eye center (0 = inner corner, 1 = outer wing)
    outer_t = np.clip((np.abs(nx - 0.50) - 0.03) / 0.38, 0.0, 1.0)
    src_a = arr[..., 3]
    darkness = 1.0 - arr[..., :3].mean(axis=-1)

    # Core bold upper liner band + crisp outer wing flick; soften pale grey upper bleed
    core = np.clip((src_a * (0.40 + 1.15 * darkness) - 0.14) * 2.2, 0.0, 1.0)
    wing_boost = np.clip((outer_t - 0.60) / 0.40, 0.0, 1.0) * np.clip(src_a * 2.5, 0.0, 1.0)
    # Delicate lower-outer corner accent (ny > 0.44, outer half only)
    lower_outer = np.clip((ny - 0.445) / 0.03, 0.0, 1.0) * np.clip((outer_t - 0.52) / 0.35, 0.0, 1.0) * np.clip(src_a * 2.8, 0.0, 1.0)
    lower_inner_cut = np.where((ny > 0.442) & (outer_t < 0.55), 0.0, 1.0)

    alpha = np.clip(np.maximum(core, np.maximum(wing_boost * 0.95, lower_outer * 0.72)) * lower_inner_cut, 0.0, 1.0)
    ink = np.array([0.125, 0.085, 0.175], dtype=np.float32)  # rich anime dark violet-espresso
    rgba = np.dstack([np.broadcast_to(ink, (h, w, 3)), alpha])
    Image.fromarray((np.clip(rgba, 0.0, 1.0) * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_FaceEyeline.png"), optimize=True
    )


def make_vesper_face_eyelash():
    """Replace spiky childish moe lashes with sleek, refined outer-wing lashes aligned to Shino FaceEyelash UV."""
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_FaceEyelash_00.png")).convert("RGBA")
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    outer_t = np.clip((np.abs(nx - 0.50) - 0.03) / 0.42, 0.0, 1.0)
    src_a = arr[..., 3]
    darkness = 1.0 - arr[..., :3].mean(axis=-1)

    outer_wing = np.clip((outer_t - 0.54) / 0.36, 0.0, 1.0)
    height_allow = np.clip((ny - (0.45 - 0.24 * outer_wing)) / 0.10, 0.0, 1.0)
    core = np.clip((src_a * (0.45 + 1.1 * darkness) - 0.18) * 2.4, 0.0, 1.0)
    alpha = np.clip(core * height_allow * (0.35 + 0.65 * outer_wing), 0.0, 1.0)

    ink = np.array([0.125, 0.085, 0.175], dtype=np.float32)
    rgba = np.dstack([np.broadcast_to(ink, (h, w, 3)), alpha])
    Image.fromarray((np.clip(rgba, 0.0, 1.0) * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_FaceEyelash.png"), optimize=True
    )


def make_vesper_face_brow():
    """Paint crisp, slender, softly arched indigo eyebrows aligned to Shino FaceBrow UV."""
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_FaceBrow_00.png")).convert("RGBA")
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    src_a = arr[..., 3]

    alpha = np.clip((src_a - 0.12) * 2.4, 0.0, 1.0)
    ink = np.array([0.140, 0.170, 0.320], dtype=np.float32)  # soft indigo-slate
    rgba = np.dstack([np.broadcast_to(ink, (h, w, 3)), alpha])
    Image.fromarray((np.clip(rgba, 0.0, 1.0) * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_FaceBrow.png"), optimize=True
    )


def make_vesper_hair():
    # Luminous anime twilight-indigo outer hair matching Vesper_Avatar_Closeup.png
    size = 1024
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_Hair_00_01.png")).convert("RGBA")
    src = src.resize((size, size), Image.Resampling.LANCZOS)
    src_arr = np.array(src, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size

    lum = src_arr[..., :3].mean(axis=-1)
    micro = 1.0 + 0.080 * np.sin(u * 2.0 * math.pi * 190.0 + 0.8 * np.sin(v * 16.0))
    strand_lum = np.clip(np.power(np.clip(lum * 1.08, 0.14, 1.0), 0.72) * micro, 0.24, 1.12)

    root_col = np.array([0.075, 0.095, 0.175], dtype=np.float32)
    mid_col = np.array([0.115, 0.145, 0.265], dtype=np.float32)
    tip_col = np.array([0.105, 0.138, 0.255], dtype=np.float32)

    base = np.where(
        v[..., None] < 0.28,
        root_col * (1.0 - v[..., None] / 0.28) + mid_col * (v[..., None] / 0.28),
        np.where(
            v[..., None] < 0.74,
            mid_col,
            mid_col * (1.0 - (v[..., None] - 0.74) / 0.26) + tip_col * ((v[..., None] - 0.74) / 0.26),
        ),
    )

    sheen = np.exp(-((v - 0.40) / 0.11) ** 2) * np.clip((lum - 0.48) * 2.0, 0.0, 1.0)
    tip_glow = np.clip((v - 0.78) / 0.22, 0.0, 1.0) * np.clip((lum - 0.46) * 1.4, 0.0, 1.0)
    icy_col = np.array([0.46, 0.56, 0.78], dtype=np.float32)
    rgb = base * strand_lum[..., None] + icy_col * (sheen[..., None] * 0.22 + tip_glow[..., None] * 0.08)
    rgba = np.dstack([np.clip(rgb, 0.0, 1.0), src_arr[..., 3]])
    Image.fromarray((rgba * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_Hair.png"), optimize=True
    )


def make_vesper_hair_inner():
    # Soft luminous pastel lavender-periwinkle inner under-dye hair layer
    size = 1024
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_Hair_00_01.png")).convert("RGBA")
    src = src.resize((size, size), Image.Resampling.LANCZOS)
    src_arr = np.array(src, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size

    lum = src_arr[..., :3].mean(axis=-1)
    micro = 1.0 + 0.065 * np.sin(u * 2.0 * math.pi * 190.0 + 0.8 * np.sin(v * 16.0))
    strand_lum = np.clip((0.78 + 0.28 * lum) * micro, 0.64, 1.12)

    root_col = np.array([0.38, 0.45, 0.62], dtype=np.float32)
    mid_col = np.array([0.54, 0.62, 0.78], dtype=np.float32)
    tip_col = np.array([0.64, 0.71, 0.85], dtype=np.float32)

    base = np.where(
        v[..., None] < 0.30,
        root_col * (1.0 - v[..., None] / 0.30) + mid_col * (v[..., None] / 0.30),
        np.where(
            v[..., None] < 0.74,
            mid_col,
            mid_col * (1.0 - (v[..., None] - 0.74) / 0.26) + tip_col * ((v[..., None] - 0.74) / 0.26),
        ),
    )

    rgb = base * strand_lum[..., None]
    rgba = np.dstack([np.clip(rgb, 0.0, 1.0), src_arr[..., 3]])
    Image.fromarray((rgba * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_Hair_Inner.png"), optimize=True
    )


def make_vesper_body():
    src = Image.open(os.path.join(SHINO_TEX, "F00_000_Body_00.png")).convert("RGBA")
    arr = np.array(src, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / w
    ny = yy / h

    # Keep natural smooth porcelain skin on arms/legs; darken inner briefs liner safely beneath shorts/skirt
    briefs = (nx > 0.24) & (nx < 0.76) & (ny > 0.47) & (ny < 0.63)
    arr[..., :3] = np.where(briefs[..., None], arr[..., :3] * 0.12 + np.array([0.045, 0.055, 0.088]), arr[..., :3])

    # Clean Shino's painted lower-calf socks + top anti-aliased border (bottom-left & bottom-right corners)
    calf_socks = (ny > 0.740) & ((nx < 0.244) | (nx > 0.756))
    skin_sample = arr[int(h * 0.62), int(w * 0.12), :3]
    arr[..., :3] = np.where(calf_socks[..., None], skin_sample, arr[..., :3])

    # Subtle 3D anatomical limb shading (knee cap warm blush/highlight, calf & elbow curvature)
    for leg_cx in (0.125, 0.875):
        knee_hi = np.exp(-(((nx - leg_cx) / 0.042) ** 2 + ((ny - 0.618) / 0.022) ** 2))
        arr[..., :3] = np.clip(arr[..., :3] + np.array([0.045, 0.032, 0.028]) * knee_hi[..., None], 0, 1)
        knee_sh = np.exp(-(((nx - leg_cx) / 0.048) ** 2 + ((ny - 0.642) / 0.016) ** 2))
        arr[..., :3] = arr[..., :3] * (1.0 - knee_sh[..., None] * 0.12) + np.array([0.86, 0.66, 0.64]) * (knee_sh[..., None] * 0.12)
        side_edge = np.clip((np.abs(nx - leg_cx) - 0.072) / 0.055, 0.0, 1.0) * (ny > 0.45)
        arr[..., :3] = arr[..., :3] * (1.0 - side_edge[..., None] * 0.10)

    for arm_cx in (0.115, 0.885):
        elbow_warm = np.exp(-(((nx - arm_cx) / 0.048) ** 2 + ((ny - 0.235) / 0.028) ** 2))
        arr[..., :3] = arr[..., :3] * (1.0 - elbow_warm[..., None] * 0.12) + np.array([0.96, 0.72, 0.69]) * (elbow_warm[..., None] * 0.12)

    out = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGBA")
    out.save(os.path.join(VESPER_TEX, "Vesper_Body.png"), optimize=True)


def make_outfit_fabric_textures():
    """Generate 2048x2048 Albedo, Normal, and 4-channel MiHoYo LightMap with AAA tactile twill & ripstop weave."""
    size = 2048
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx * (2.0 * math.pi / 6.0)
    v = yy * (2.0 * math.pi / 6.0)
    micro_x = np.cos(xx * (2.0 * math.pi / 24.0)) ** 10
    micro_y = np.cos(yy * (2.0 * math.pi / 24.0)) ** 10
    ripstop = np.maximum(micro_x, micro_y)

    weave = 0.52 * np.sin(u + v) + 0.30 * np.cos(u - v) + 0.36 * ripstop
    albedo = np.clip(0.955 + weave * 0.036, 0.85, 1.0)
    alb_rgb = np.stack([albedo, albedo, np.clip(albedo * 1.015, 0, 1)], axis=-1)
    Image.fromarray((alb_rgb * 255.0).astype(np.uint8), "RGB").save(
        os.path.join(VESPER_TEX, "Vesper_Outfit_Albedo.png"), optimize=True
    )

    # Tactile diagonal weave normal map + low-frequency cloth micro-ripple waves for 3D close-up depth
    ripple_u = xx * (2.0 * math.pi / 128.0) + yy * (2.0 * math.pi / 192.0)
    ripple_v = xx * (2.0 * math.pi / 160.0) - yy * (2.0 * math.pi / 140.0)
    dx = (
        np.cos(u + v) * 0.18
        - np.sin(u - v) * 0.12
        - np.sin(xx * (2.0 * math.pi / 24.0)) * (micro_x * 0.14)
        + np.cos(ripple_u) * 0.09
    )
    dy = (
        np.cos(u + v) * 0.18
        + np.sin(u - v) * 0.12
        - np.sin(yy * (2.0 * math.pi / 24.0)) * (micro_y * 0.14)
        + np.sin(ripple_v) * 0.09
    )
    nz = np.ones_like(dx)
    norm = np.stack([dx, dy, nz], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    n_rgb = np.clip(norm * 0.5 + 0.5, 0.0, 1.0)
    Image.fromarray((n_rgb * 255.0).astype(np.uint8), "RGB").save(
        os.path.join(VESPER_TEX, "Vesper_Outfit_Normal.png"), optimize=True
    )

    # 4-channel MiHoYo LightMap: R=subtle weave AO, G=silky SpecMask, B=Metal=0, A=200
    lm_r = np.clip(0.93 + weave * 0.052, 0.82, 1.0)
    lm_g = np.clip(0.56 + ripstop * 0.18, 0.42, 0.80)
    lm_b = np.zeros_like(lm_r)
    lm_a = np.full_like(lm_r, 0.78)
    lightmap = np.stack([lm_r, lm_g, lm_b, lm_a], axis=-1)
    Image.fromarray(np.rint(lightmap * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_Outfit_LightMap.png"), optimize=True
    )


def make_leather_normal():
    """Generate 1024x1024 fine pebbled synthetic PU leather normal map for tactical belts, straps, holster & gloves."""
    size = 1024
    rng = np.random.default_rng(4042)
    # Multi-frequency smooth pebbled cellular grain via periodic interference + soft noise
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    p1 = np.sin(xx * (2.0 * math.pi / 16.0) + 0.6 * np.sin(yy * (2.0 * math.pi / 32.0)))
    p2 = np.sin(yy * (2.0 * math.pi / 16.0) + 0.6 * np.cos(xx * (2.0 * math.pi / 32.0)))
    grain = np.tanh((p1 * p2) * 1.8) * 0.65
    noise = rng.normal(0.0, 0.25, (size, size)).astype(np.float32)
    height = grain + noise
    # Smooth slightly with 3x3 average for clean mipmapping
    h_img = Image.fromarray(np.clip((height * 0.35 + 0.5) * 255.0, 0, 255).astype(np.uint8), "L")
    h_smooth = np.array(h_img.filter(ImageFilter.GaussianBlur(radius=1.1)), dtype=np.float32) / 255.0

    dx = (np.roll(h_smooth, -1, axis=1) - np.roll(h_smooth, 1, axis=1)) * 2.4
    dy = (np.roll(h_smooth, -1, axis=0) - np.roll(h_smooth, 1, axis=0)) * 2.4
    nz = np.ones_like(dx)
    norm = np.stack([dx, dy, nz], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    n_rgb = np.clip(norm * 0.5 + 0.5, 0.0, 1.0)
    Image.fromarray((n_rgb * 255.0).astype(np.uint8), "RGB").save(
        os.path.join(VESPER_TEX, "Vesper_Leather_Normal.png"), optimize=True
    )


def make_vesper_graphics():
    """Generate 1024x1024 crisp ZZZ techwear graphic panel for back yoke & tactical lanyard."""
    size = 1024
    img = Image.new("RGBA", (size, size), (235, 232, 224, 255))
    d = ImageDraw.Draw(img)

    # Top chalk-ivory & lower obsidian-slate split with hazard vermilion accent stripe
    d.rectangle([0, 0, size, int(size * 0.34)], fill=(235, 232, 224, 255))
    d.rectangle([0, int(size * 0.34), size, int(size * 0.43)], fill=(238, 75, 34, 255))
    d.rectangle([0, int(size * 0.43), size, size], fill=(27, 33, 45, 255))

    # Crisp double-stitched border frame
    d.rectangle([22, 22, size - 22, size - 22], outline=(210, 206, 198, 220), width=4)
    for k in range(36, size - 36, 28):
        d.line([(k, 34), (k + 14, 34)], fill=(120, 128, 142, 220), width=3)
        d.line([(k, size - 34), (k + 14, size - 34)], fill=(120, 128, 142, 220), width=3)

    # Diagonal hazard chevrons on upper-right corner
    for c in range(4):
        x0 = size - 240 + c * 46
        d.polygon([(x0, 56), (x0 + 26, 56), (x0 - 28, 168), (x0 - 54, 168)], fill=(27, 33, 45, 235))

    f_big = load_display_font(124)
    f_mid = load_display_font(54)
    f_sm = load_display_font(34)

    d.text((64, 170), "04 // VESPER", font=f_big, fill=(22, 26, 36, 255), anchor="lm")
    d.text((68, 394), "KESTREL PORT AUTH  ·  PIER 04", font=f_sm, fill=(246, 244, 240, 255), anchor="lm")
    d.text((68, 560), "UNIT : NIGHT HARBOR", font=f_mid, fill=(235, 232, 224, 245), anchor="lm")
    d.text((68, 638), "TACTICAL RESPONSE DIV.", font=f_sm, fill=(148, 164, 188, 230), anchor="lm")

    # Technical barcode block
    bx = 68
    widths = [8, 4, 12, 4, 6, 10, 4, 8, 14, 4, 6, 8, 4, 12, 6, 4, 10, 8, 4, 12]
    for idx, bw in enumerate(widths):
        if idx % 2 == 0:
            d.rectangle([bx, 725, bx + bw * 2, 835], fill=(235, 232, 224, 235))
        bx += bw * 2 + 6
    d.rectangle([size - 210, 725, size - 64, 835], outline=(238, 75, 34, 240), width=5)
    d.text((size - 137, 780), "P-04", font=f_mid, fill=(238, 75, 34, 255), anchor="mm")

    img.convert("RGB").save(os.path.join(VESPER_TEX, "Vesper_Graphic_Patch.png"), optimize=True)


def make_vesper_sneaker():
    """Generate 1024x1024 anti-aliased ZZZ streetwear sneaker texture (u: heel->toe, v_up: outsole->collar)."""
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size            # 0.0 = heel, 1.0 = toe
    v = 1.0 - yy / size      # 0.0 = bottom outsole, 1.0 = upper collar (matches Unity/glTF V)

    def smoothstep(e0, e1, x):
        t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # Ergonomic sneaker panel height boundaries in UV V space
    mid_top = 0.37 - 0.06 * np.clip((u - 0.15) / 0.75, 0.0, 1.0) + 0.04 * np.exp(-((u - 0.92) / 0.12) ** 2)
    outsole_top = 0.16 + 0.045 * np.exp(-((u - 0.08) / 0.10) ** 2) + 0.08 * np.exp(-((u - 0.96) / 0.08) ** 2)

    navy_upper = np.array([0.13, 0.16, 0.23], dtype=np.float32)
    dark_rubber = np.array([0.075, 0.085, 0.115], dtype=np.float32)
    ivory_mid = np.array([0.94, 0.925, 0.885], dtype=np.float32)
    vermilion = np.array([0.94, 0.30, 0.14], dtype=np.float32)
    trim_silver = np.array([0.82, 0.86, 0.92], dtype=np.float32)

    rgb = np.broadcast_to(navy_upper, (size, size, 3)).copy()

    # Fine breathable ballistic nylon micro-mesh weave on upper vamp
    mesh_pat = 0.028 * np.sin(u * 2.0 * math.pi * 88.0) * np.sin(v * 2.0 * math.pi * 88.0)
    rgb = np.clip(rgb + mesh_pat[..., None], 0.0, 1.0)

    # Sculpted curved pearl-ivory lateral quarter panel + slanted strap graphic
    q_mask = (
        smoothstep(0.24, 0.27, u)
        * (1.0 - smoothstep(0.67 - 0.08 * (v - 0.36), 0.70 - 0.08 * (v - 0.36), u))
        * smoothstep(0.32, 0.35, v)
        * (1.0 - smoothstep(0.76, 0.79, v))
    )
    rgb = rgb * (1.0 - q_mask[..., None]) + ivory_mid * q_mask[..., None]

    # Crisp stitched seam shadow around quarter panel
    q_edge = (
        np.exp(-((u - 0.255) / 0.008) ** 2) * smoothstep(0.32, 0.36, v) * (1.0 - smoothstep(0.74, 0.78, v))
        + np.exp(-((v - 0.775) / 0.008) ** 2) * smoothstep(0.24, 0.28, u) * (1.0 - smoothstep(0.62, 0.66, u))
    )
    rgb *= (1.0 - np.clip(q_edge, 0.0, 1.0)[..., None] * 0.38)

    # Vermilion rear heel stabilizer wrap (u < 0.28, rising along heel spine)
    heel_edge = 0.29 - 0.07 * np.clip((v - 0.20) / 0.55, 0.0, 1.0)
    heel_mask = (1.0 - smoothstep(heel_edge - 0.015, heel_edge + 0.015, u)) * smoothstep(0.18, 0.21, v) * (1.0 - smoothstep(0.74, 0.77, v))
    rgb = rgb * (1.0 - heel_mask[..., None]) + vermilion * heel_mask[..., None]

    # Protective dark toe mudguard wrapping toe front
    toe_mask = smoothstep(0.73, 0.76, u) * smoothstep(0.26, 0.29, v) * (1.0 - smoothstep(0.56, 0.59, v))
    rgb = rgb * (1.0 - toe_mask[..., None]) + dark_rubber * toe_mask[..., None]

    # Sculpted ergonomic pearl-ivory athletic midsole + flex grooves + shadow bevel crease
    mid_mask = smoothstep(outsole_top - 0.012, outsole_top + 0.012, v) * (1.0 - smoothstep(mid_top - 0.012, mid_top + 0.012, v))
    mid_shade = 0.94 + 0.06 * np.sin(((v - outsole_top) / np.maximum(0.05, mid_top - outsole_top)) * math.pi)
    mid_crease = np.exp(-((v - (outsole_top + mid_top) * 0.50) / 0.012) ** 2) * 0.11
    flex_grooves = 0.06 * (np.sin(u * 2.0 * math.pi * 16.0) > 0.75).astype(np.float32) * smoothstep(0.45, 0.55, u) * (1.0 - smoothstep(0.82, 0.90, u))
    rgb = rgb * (1.0 - mid_mask[..., None]) + np.clip(ivory_mid * (mid_shade - mid_crease - flex_grooves)[..., None], 0.0, 1.0) * mid_mask[..., None]

    # Crisp thin vermilion accent pill on heel midsole
    pill_mask = smoothstep(0.08, 0.10, u) * (1.0 - smoothstep(0.24, 0.26, u)) * smoothstep(0.19, 0.21, v) * (1.0 - smoothstep(0.27, 0.29, v))
    rgb = rgb * (1.0 - pill_mask[..., None]) + vermilion * pill_mask[..., None]

    # Lugged charcoal rubber outsole + deep bottom tread ribs
    out_mask = 1.0 - smoothstep(outsole_top - 0.010, outsole_top + 0.010, v)
    tread = 1.0 - 0.30 * (v < 0.085).astype(np.float32) * (0.5 + 0.5 * np.sin(u * 2.0 * math.pi * 24.0))
    rgb = rgb * (1.0 - out_mask[..., None]) + (dark_rubber * tread[..., None]) * out_mask[..., None]

    # Crisp dark seam borders at midsole & quarter panel + 4 brushed metallic lace eyelets along upper vamp
    seam = np.exp(-((v - outsole_top) / 0.008) ** 2) + np.exp(-((v - mid_top) / 0.008) ** 2)
    rgb *= (1.0 - np.clip(seam, 0.0, 1.0)[..., None] * 0.48)
    for k in range(4):
        eu = 0.44 + k * 0.068
        ev = 0.72 - k * 0.042
        dist = np.sqrt(((u - eu) / 0.014) ** 2 + ((v - ev) / 0.016) ** 2)
        eyelet = np.exp(-np.maximum(0.0, dist - 0.55) ** 2 * 6.0) * (1.0 - np.exp(-dist * dist * 8.0))
        rgb = rgb * (1.0 - eyelet[..., None] * 0.85) + trim_silver * (eyelet[..., None] * 0.85)

    rgba = np.dstack([np.clip(rgb, 0.0, 1.0), np.ones((size, size), dtype=np.float32)])
    Image.fromarray((rgba * 255.0).astype(np.uint8), "RGBA").save(
        os.path.join(VESPER_TEX, "Vesper_Sneaker.png"), optimize=True
    )


def draw_industrial_sign(filename, w, h, bg_top, bg_bot, accent1, accent2, title, sub, tag_text, vertical=False):
    # Grounded weathered brushed-steel & smoked glass panel (non-cartoony)
    rng = np.random.default_rng(abs(hash(filename)) % (2 ** 31))
    arr = np.zeros((h, w, 4), dtype=np.float32)
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    arr[..., :3] = np.array(bg_top, dtype=np.float32) * (1.0 - t) + np.array(bg_bot, dtype=np.float32) * t

    # Fine horizontal brushed aluminum grain + subtle edge vignette
    brush = rng.normal(0.0, 2.2, (h, 1, 1)).astype(np.float32) + rng.normal(0.0, 1.1, (h, w, 1)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vx = (xx / w - 0.5) * 2.0
    vy = (yy / h - 0.5) * 2.0
    vig = 1.0 - 0.24 * np.clip(vx * vx + vy * vy, 0.0, 1.2)
    arr[..., :3] = np.clip((arr[..., :3] + brush) * vig[..., None], 0.0, 255.0)
    arr[..., 3] = 255.0
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    pad = 20
    # Crisp thin anodized metal frame + inner hairline + corner rivets
    d.rectangle([pad, pad, w - pad, h - pad], outline=(92, 104, 120, 230), width=4)
    d.rectangle([pad + 10, pad + 10, w - pad - 10, h - pad - 10], outline=accent1 + (175,), width=2)
    for rx in (pad + 22, w - pad - 22):
        for ry in (pad + 22, h - pad - 22):
            d.ellipse([rx - 4, ry - 4, rx + 4, ry + 4], fill=(128, 138, 152, 220))

    if vertical:
        # Stacked uppercase words with clean divider bar for architectural blade signage
        words = title.split(" ")
        f_main = load_display_font(int(w * 0.175))
        f_sub = load_display_font(int(w * 0.115))
        f_tag = load_display_font(int(w * 0.095))
        d.rectangle([pad + 24, pad + 26, w - pad - 24, pad + 64], fill=accent2 + (220,))
        d.text((w // 2, pad + 45), tag_text, font=f_tag, fill=(14, 16, 20, 255), anchor="mm")

        lines = words if len(words) <= 3 else [title]
        block_h = len(lines) * int(w * 0.22)
        start_y = int(h * 0.44) - block_h // 2 + int(w * 0.11)
        for idx, line in enumerate(lines):
            d.text((w // 2, start_y + idx * int(w * 0.22)), line, font=f_main, fill=(238, 240, 244, 248), anchor="mm")

        d.line([(pad + 44, h - 138), (w - pad - 44, h - 138)], fill=accent1 + (190,), width=3)
        d.text((w // 2, h - 86), sub, font=f_sub, fill=accent1 + (240,), anchor="mm")
    else:
        f_main = load_display_font(int(h * 0.24))
        f_sub = load_display_font(int(h * 0.095))
        f_tag = load_display_font(int(h * 0.068))

        d.rectangle([pad + 28, pad + 26, pad + 178, pad + 62], fill=accent2 + (225,))
        d.text((pad + 103, pad + 44), tag_text, font=f_tag, fill=(14, 16, 20, 255), anchor="mm")
        d.line([(pad + 196, pad + 44), (w - pad - 32, pad + 44)], fill=(86, 98, 114, 180), width=2)

        d.text((w // 2, int(h * 0.45)), title, font=f_main, fill=(238, 240, 244, 250), anchor="mm")
        d.line([(w // 2 - 220, int(h * 0.65)), (w // 2 + 220, int(h * 0.65))], fill=accent1 + (165,), width=2)
        d.text((w // 2, int(h * 0.77)), sub, font=f_sub, fill=accent1 + (238,), anchor="mm")

    # Subtle realistic backlight diffusion halo (never cartoony blow-out)
    halo = layer.filter(ImageFilter.GaussianBlur(radius=5))
    halo_arr = np.array(halo, dtype=np.float32)
    halo_arr[..., 3] *= 0.42
    img = Image.alpha_composite(img, Image.fromarray(halo_arr.astype(np.uint8), "RGBA"))
    img = Image.alpha_composite(img, layer)
    img.convert("RGB").save(os.path.join(NEON_DIR, filename))


def make_vending_front():
    w, h = 512, 1024
    img = Image.new("RGBA", (w, h), (22, 26, 32, 255))
    d = ImageDraw.Draw(img)

    # Anodized gunmetal header with clean English branding
    d.rectangle([28, 28, w - 28, 122], fill=(28, 34, 42, 255), outline=(110, 124, 142, 255), width=3)
    d.rectangle([28, 114, w - 28, 122], fill=(224, 168, 82, 240))
    f_hdr = load_display_font(34)
    d.text((w // 2, 72), "BEVERAGE & RATION  ·  24H", font=f_hdr, fill=(236, 238, 242, 255), anchor="mm")

    # Realistic soft-lit interior glass shelf display
    d.rectangle([36, 144, w - 36, 560], fill=(152, 168, 180, 255), outline=(66, 76, 90, 255), width=5)
    palette = [
        (178, 62, 68), (64, 118, 152), (196, 148, 64),
        (82, 112, 104), (156, 84, 62), (96, 104, 124),
    ]
    for row in range(3):
        ry = 176 + row * 124
        d.rectangle([44, ry + 86, w - 44, ry + 102], fill=(38, 44, 52, 255))
        for col in range(6):
            cx = 62 + col * 68
            col_can = palette[(row * 3 + col) % len(palette)]
            d.rounded_rectangle([cx, ry + 16, cx + 44, ry + 84], radius=6, fill=col_can + (255,))
            d.rectangle([cx + 6, ry + 32, cx + 38, ry + 46], fill=(234, 234, 230, 195))
        d.rectangle([44, ry + 90, w - 44, ry + 96], fill=(210, 198, 170, 200))

    # Brushed steel lower placard + keypad
    d.rectangle([36, 584, 300, 748], fill=(26, 32, 40, 255), outline=(88, 98, 112, 255), width=3)
    f_ad = load_display_font(32)
    f_sm = load_display_font(22)
    d.text((168, 642), "COLD / HOT", font=f_ad, fill=(228, 174, 88, 255), anchor="mm")
    d.text((168, 694), "HARBOR VEND 04", font=f_sm, fill=(208, 218, 230, 255), anchor="mm")

    d.rectangle([324, 584, w - 36, 748], fill=(20, 24, 30, 255), outline=(74, 84, 98, 255), width=3)
    for r in range(3):
        for c in range(3):
            bx = 342 + c * 42
            by = 606 + r * 42
            d.rectangle([bx, by, bx + 30, by + 30], fill=(78, 96, 118, 220), outline=(140, 160, 182, 200), width=1)

    # Dark pickup chute
    d.rectangle([44, 780, w - 44, 940], fill=(10, 12, 16, 255), outline=(65, 75, 88, 255), width=4)
    d.rectangle([58, 794, w - 58, 810], fill=(130, 146, 164, 150))

    img.convert("RGB").save(os.path.join(NEON_DIR, "Sign_VendingFront.png"))


def make_holo_banner():
    w, h = 512, 1024
    img = Image.new("RGBA", (w, h), (18, 23, 31, 242))
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, w - 16, h - 16], outline=(104, 118, 138, 240), width=5)
    d.rectangle([30, 30, w - 30, h - 30], outline=(216, 164, 82, 200), width=2)

    # Subtle industrial warning chevrons at top
    for y in range(62, 165, 32):
        d.line([(62, y), (w // 2, y + 22), (w - 62, y)], fill=(216, 164, 82, 195), width=4)

    f_title = load_display_font(78)
    f_sub = load_display_font(50)
    f_small = load_display_font(38)
    d.text((w // 2, 310), "HARBOR", font=f_title, fill=(236, 240, 245, 255), anchor="mm")
    d.text((w // 2, 415), "PATROL", font=f_title, fill=(236, 240, 245, 255), anchor="mm")
    d.line([(92, 505), (w - 92, 505)], fill=(216, 164, 82, 220), width=3)
    d.text((w // 2, 600), "SECTOR 04", font=f_sub, fill=(224, 172, 88, 255), anchor="mm")
    d.text((w // 2, 685), "PIER AVENUE", font=f_small, fill=(182, 196, 214, 245), anchor="mm")
    d.text((w // 2, 865), "MARITIME DIV.", font=f_small, fill=(156, 174, 196, 235), anchor="mm")

    img.convert("RGB").save(os.path.join(NEON_DIR, "Sign_HoloBanner.png"))


def main():
    make_vesper_face_sdf()
    make_vesper_toon_ramp()
    make_vesper_face()
    make_vesper_face_eyeline()
    make_vesper_face_eyelash()
    make_vesper_face_brow()
    make_vesper_eye_iris()
    make_vesper_hair()
    make_vesper_hair_inner()
    make_vesper_body()
    make_outfit_fabric_textures()
    make_leather_normal()
    make_vesper_graphics()
    make_vesper_sneaker()

    draw_industrial_sign(
        "Sign_NeonHarbor.png", 1024, 512,
        (16, 20, 26), (24, 30, 38),
        (232, 176, 88), (186, 204, 224),
        "HARBOR SECTOR 04", "MARITIME SECURITY CHECKPOINT  ·  PIER 04", "AUTH-04"
    )
    draw_industrial_sign(
        "Sign_TideMarket.png", 1024, 512,
        (18, 21, 26), (28, 26, 26),
        (235, 178, 86), (222, 218, 208),
        "TIDE MARKET", "WHARF PROVISIONS & EXCHANGE  ·  24H", "DOCK 04"
    )
    draw_industrial_sign(
        "Sign_Arcade.png", 512, 1024,
        (18, 20, 26), (26, 22, 28),
        (212, 92, 98), (224, 186, 128),
        "DOCKSIDE LOUNGE", "PIER 04", "24H", vertical=True
    )
    draw_industrial_sign(
        "Sign_Cafe.png", 512, 1024,
        (20, 22, 26), (28, 24, 20),
        (224, 174, 96), (220, 210, 194),
        "NIGHT ROASTERS", "ESPRESSO", "OPEN", vertical=True
    )
    draw_industrial_sign(
        "Sign_Mecha.png", 1024, 512,
        (15, 21, 28), (22, 30, 38),
        (152, 198, 228), (228, 166, 78),
        "MECHA BAY 02", "AUTOMATON SERVICE & CUSTOMS INSPECTION", "BAY-02"
    )
    draw_industrial_sign(
        "Sign_Supply.png", 1024, 512,
        (18, 20, 26), (25, 22, 26),
        (214, 220, 232), (206, 84, 92),
        "TACTICAL ARMORY", "ORDNANCE & FIELD LOGISTICS DEPOT", "SEC-04"
    )
    make_vending_front()
    make_holo_banner()

    # Architectural backlit signage & stenciled harbor placards (eliminates bare TextMesh stickers)
    draw_industrial_sign(
        "Sign_VendingHeader.png", 1024, 256,
        (20, 24, 34), (28, 34, 48),
        (238, 178, 86), (92, 210, 248),
        "BEVERAGE & RATION", "COLD / HOT  ·  CREDITS ACCEPTED", "24H"
    )
    draw_industrial_sign(
        "Sign_CustomsPier04.png", 1024, 512,
        (16, 20, 28), (24, 30, 42),
        (236, 174, 84), (104, 204, 244),
        "CUSTOMS PIER 04", "FREIGHT CLEARANCE & PORT INSPECTION", "BERTH-04"
    )
    draw_industrial_sign(
        "Sign_NorthGantry.png", 1024, 512,
        (16, 22, 30), (22, 32, 44),
        (110, 214, 248), (236, 174, 84),
        "NORTH GANTRY", "HEAVY CRANE SECTOR  ·  RESTRICTED", "ZONE-N"
    )
    draw_industrial_sign(
        "Sign_LanternHouse.png", 1024, 512,
        (20, 20, 28), (32, 24, 34),
        (238, 168, 88), (224, 96, 110),
        "LANTERN HOUSE", "HARBOR BISTRO & LATE PROVISIONS", "OPEN"
    )
    draw_industrial_sign(
        "Sign_Signal02.png", 1024, 512,
        (16, 22, 32), (24, 32, 46),
        (96, 214, 248), (236, 176, 86),
        "SIGNAL 02", "VESSEL TRAFFIC & PIER CHECKPOINT", "NAV-02"
    )
    draw_industrial_sign(
        "Sign_MarketTransit.png", 1024, 512,
        (18, 22, 30), (26, 28, 40),
        (236, 176, 88), (112, 212, 244),
        "MARKET TRANSIT", "EAST PIER CORRIDOR  ·  PASSAGE 02", "ROUTE-02"
    )
    draw_industrial_sign(
        "Sign_Container04.png", 1024, 384,
        (28, 38, 54), (20, 28, 42),
        (230, 172, 82), (214, 222, 232),
        "KESTREL FREIGHT", "INTERMODAL UNIT HBR-0442  ·  TARE 24T", "ISO-40"
    )
    print("Generated all Vesper and grounded English Harbor textures successfully.")


if __name__ == "__main__":
    main()

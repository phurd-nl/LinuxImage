#!/usr/bin/env python3
"""Nextlink artwork for the Windows-style desktop: wallpaper, Start button, login logo, penguin.

Every picture here is drawn in code, so nothing is copied from Microsoft or a stock library.
The Nextlink mark and wordmark paths are the company's own logo, taken unchanged from
NextApp/frontend/public/assets/Nextlink_logo_wide_dark.svg. The penguin is our own drawing
(simple shapes), not the Tux artwork.
"""
from __future__ import annotations

GOLD = "#FAA21B"
BLUE = "#1D5BD6"
GREY = "#6D7070"
CHARCOAL = ("#0E1014", "#161A21")

# The official mark: a gold disc with the N cut out. Logo viewBox units, mark at 0..37.
MARK_PATHS = (
    '<path d="M126.344,205.012a18.533,18.533,0,1,0-23.843,17.75V199.334h3.572q1.385,1.455,2.982,3.451'
    't3.209,4.145q1.612,2.151,3.121,4.318t2.688,4.04V199.334h4.335V216.4a18.433,18.433,0,0,0,3.936-11.391" '
    'transform="translate(-89.279 -186.48)"/>'
    '<path d="M116.436,218.353q-1.56-2.307-3.174-4.474t-3.069-3.9V227.3c.337.018.669.051,1.01.051a18.417,'
    '18.417,0,0,0,9.409-2.586c-.374-.6-.753-1.2-1.16-1.837q-1.457-2.271-3.018-4.578" '
    'transform="translate(-92.671 -190.291)"/>'
)
MARK_SIZE = 37.07
# The wordmark letters after the mark: EXT in gold, LINK in the second colour.
WORDMARK_GOLD = (
    '<path d="M141.366,201.822v24.034h16.266v-3.71h-11.9V215.1h9.85v-3.641h-9.85v-5.931H156.8v-3.711Z" transform="translate(-97.727 -188.968)"/>'
    '<path d="M185.141,225.857a48.517,48.517,0,0,0-2.537-4.164q-1.527-2.275-3.2-4.388-.691.828-1.5,1.975t-1.621,2.342q-.811,1.2-1.5,2.311t-1.105,1.924h-4.995q1.595-2.884,3.686-5.92t4.537-6.361l-7.875-11.754h5.2l5.261,7.89,5.284-7.89h4.994l-7.786,11.629q2.7,3.52,4.775,6.665t3.5,5.741Z" transform="translate(-102.159 -188.968)"/>'
    '<path d="M220.9,201.822v3.78h-7.387v20.255h-4.4V205.6h-7.389v-3.78Z" transform="translate(-107.517 -188.968)"/>'
)
WORDMARK_LINK = (
    '<path d="M249.451,222.077v3.78H234.26V201.822h4.37v20.255Z" transform="translate(-112.795 -188.968)"/>'
    '<rect width="4.37" height="24.035" transform="translate(145.431 12.854)"/>'
    '<path d="M298.476,225.857q-1.18-1.976-2.636-4.248t-3.018-4.578q-1.56-2.306-3.174-4.474t-3.069-3.9v17.2h-4.3V201.822h3.572q1.387,1.457,2.983,3.451t3.209,4.145q1.614,2.15,3.122,4.318t2.688,4.039V201.822h4.336v24.035Z" transform="translate(-120.583 -188.968)"/>'
    '<path d="M333.772,225.857q-.9-1.387-2.081-2.913T329.211,220q-1.3-1.421-2.687-2.705a25.415,25.415,0,0,0-2.74-2.219v10.786h-4.371V201.822h4.371v9.919q1.144-1.142,2.393-2.445t2.48-2.636q1.23-1.335,2.342-2.583t2.011-2.255h5.237q-1.144,1.318-2.428,2.74t-2.636,2.86q-1.352,1.44-2.722,2.863t-2.689,2.7a32.328,32.328,0,0,1,2.966,2.584q1.509,1.474,2.966,3.157t2.792,3.5q1.335,1.82,2.445,3.623Z" transform="translate(-126.606 -188.968)"/>'
)
WORDMARK_W, WORDMARK_H = 212.336, 37.067

# Hidden penguin: low contrast on purpose. Tests hold it under these.
PENGUIN_HIDDEN_MAX_OPACITY = 0.45


def mark(x: float, y: float, size: float, fill: str = GOLD, extra: str = "") -> str:
    s = size / MARK_SIZE
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" fill="{fill}" {extra}>{MARK_PATHS}</g>'


def wordmark(x: float, y: float, width: float, gold: str = GOLD, link: str = "#FFFFFF", opacity: float = 1) -> str:
    s = width / WORDMARK_W
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" opacity="{opacity}">'
            f'<g fill="{gold}">{MARK_PATHS}{WORDMARK_GOLD}</g><g fill="{link}">{WORDMARK_LINK}</g></g>')


def _hidden_penguin(cx: float, cy: float, h: float) -> str:
    """Just a head, eyes and beak, meant to sit half behind the mark. About h px tall."""
    r = h / 2
    return (
        f'<g id="peeking-penguin" opacity="{PENGUIN_HIDDEN_MAX_OPACITY}">'
        f'<ellipse cx="{cx}" cy="{cy}" rx="{r * 0.92:.1f}" ry="{r:.1f}" fill="#05070A"/>'
        f'<ellipse cx="{cx + r * 0.18:.1f}" cy="{cy + r * 0.22:.1f}" rx="{r * 0.55:.1f}" ry="{r * 0.6:.1f}" fill="#2A2F38"/>'
        f'<circle cx="{cx + r * 0.05:.1f}" cy="{cy - r * 0.22:.1f}" r="{r * 0.17:.1f}" fill="#C9CED6"/>'
        f'<circle cx="{cx + r * 0.45:.1f}" cy="{cy - r * 0.22:.1f}" r="{r * 0.17:.1f}" fill="#C9CED6"/>'
        f'<circle cx="{cx + r * 0.1:.1f}" cy="{cy - r * 0.2:.1f}" r="{r * 0.08:.1f}" fill="#05070A"/>'
        f'<circle cx="{cx + r * 0.5:.1f}" cy="{cy - r * 0.2:.1f}" r="{r * 0.08:.1f}" fill="#05070A"/>'
        f'<path d="M {cx + r * 0.12:.1f} {cy + r * 0.05:.1f} L {cx + r * 0.38:.1f} {cy + r * 0.05:.1f} '
        f'L {cx + r * 0.25:.1f} {cy + r * 0.3:.1f} Z" fill="{GOLD}"/>'
        '</g>'
    )


def wallpaper_svg(dark: bool = True, wordmark_corner: bool = True) -> str:
    """Layered blue folds over charcoal, lit in gold from the upper right, with the Nextlink mark.

    3840x2160, scales to any screen. The mark floats right of centre (clear of a centred Start
    menu) and a penguin peeks out from behind its lower-right edge.
    """
    W, H = 3840, 2160
    if dark:
        base = ("#0E1117", "#122247")
        folds = (("#071737", "#0E2C69", 1.0), ("#0A2355", "#15409A", 1.0), ("#0F3478", BLUE, 1.0),
                 ("#174AA8", "#3471DE", 1.0))
        rim, glow, word_link, word_op = GOLD, GOLD, "#FFFFFF", 0.55
    else:
        base = ("#F4F1EC", "#E9E4DC")
        folds = (("#BCD0F4", "#9BB9F0", 0.9), ("#8FB1F0", "#5F8FEA", 0.9), ("#4F84E6", BLUE, 0.88),
                 ("#2A64D8", "#1A4FB8", 0.85))
        rim, glow, word_link, word_op = GOLD, "#FFD48A", GREY, 0.75
    # Each fold: a long S-curve from bottom left up to the right. Later folds sit in front.
    curves = (
        "M -300 1500 C 500 1150, 1250 1700, 2050 1050 S 3300 250, 4200 420",
        "M -300 1720 C 650 1380, 1450 1900, 2300 1300 S 3450 650, 4200 820",
        "M -300 1960 C 800 1650, 1650 2080, 2550 1580 S 3600 1080, 4200 1220",
        "M -300 2200 C 950 1950, 1850 2250, 2800 1900 S 3750 1500, 4200 1640",
    )
    defs = [
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{base[0]}"/>'
        f'<stop offset="1" stop-color="{base[1]}"/></linearGradient>',
        f'<radialGradient id="glow" cx="0.78" cy="0.18" r="0.6"><stop offset="0" stop-color="{glow}" stop-opacity="{0.22 if dark else 0.35}"/>'
        f'<stop offset="0.5" stop-color="{glow}" stop-opacity="{0.06 if dark else 0.1}"/><stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>',
        '<filter id="shadow" x="-10%" y="-10%" width="120%" height="140%"><feGaussianBlur stdDeviation="40"/></filter>',
        '<filter id="soft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.5"/></filter>',
        '<filter id="halo" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="70"/></filter>',
    ]
    body = [f'<rect width="{W}" height="{H}" fill="url(#bg)"/>', f'<rect width="{W}" height="{H}" fill="url(#glow)"/>']
    for i, (curve, (c0, c1, op)) in enumerate(zip(curves, folds)):
        defs.append(f'<linearGradient id="f{i}" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="{c0}"/>'
                    f'<stop offset="0.6" stop-color="{c1}"/><stop offset="1" stop-color="{c0}"/></linearGradient>')
        area = f"{curve} L 4200 2500 L -300 2500 Z"
        body.append(f'<path d="{area}" fill="#000" opacity="{0.45 if dark else 0.18}" filter="url(#shadow)" transform="translate(0 -30)"/>')
        body.append(f'<path d="{area}" fill="url(#f{i})" opacity="{op}" filter="url(#soft)"/>')
        # Gold rim light along the top edge of each fold, strongest on the right.
        defs.append(f'<linearGradient id="r{i}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{rim}" stop-opacity="0"/>'
                    f'<stop offset="0.55" stop-color="{rim}" stop-opacity="{0.10 + 0.05 * i:.2f}"/>'
                    f'<stop offset="1" stop-color="{rim}" stop-opacity="{0.45 if dark else 0.55}"/></linearGradient>')
        body.append(f'<path d="{curve}" fill="none" stroke="url(#r{i})" stroke-width="{5 - i}" stroke-linecap="round"/>')
    # The mark, right of centre, with a soft gold halo behind it and the penguin peeking out.
    mx, my, ms = 2780, 520, 330
    c, r = mx + ms / 2, ms / 2
    body.append(f'<circle cx="{c}" cy="{my + r}" r="{ms * 0.6}" fill="{GOLD}" opacity="{0.16 if dark else 0.25}" filter="url(#halo)"/>')
    # Head centre just inside the disc's right edge (clear of the N cut-out)'s lower-right edge, so the disc hides half of it.
    body.append(_hidden_penguin(c + (r - 2) * 0.95, my + r + (r - 2) * 0.31, 60))
    body.append(mark(mx, my, ms, GOLD, 'opacity="0.96"'))
    if wordmark_corner:  # off on the login screen, which shows the full logo itself
        body.append(wordmark(W - 560, H - 230, 440, GOLD, word_link, word_op))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<defs>{"".join(defs)}</defs>{"".join(body)}</svg>\n')


def start_icon_svg() -> str:
    """Start button: the official gold N mark, crisp, nothing added."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
            f'{mark(2, 2, 60)}</svg>\n')


def login_logo_svg() -> str:
    """Login screen logo: the wide logo for dark backgrounds (gold, LINK in white)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WORDMARK_W}" height="{WORDMARK_H}" '
            f'viewBox="0 0 {WORDMARK_W} {WORDMARK_H}">{wordmark(0, 0, WORDMARK_W)}</svg>\n')


# ---- The walking penguin: front view, 128x160 frames, our own drawing ----
INK, INK_HI, BELLY, BEAK, FEET = "#1C1F26", "#3A404C", "#F6F2EA", GOLD, "#F08C1A"


def penguin_frame(pose: str) -> str:
    """pose: left, right (which foot is lifted), wave (right flipper up), blink (eyes shut)."""
    lf_y, rf_y = (144, 151) if pose == "left" else (151, 144) if pose == "right" else (151, 151)
    if pose == "blink":
        eyes = ('<path d="M47 52 q6 5 12 0 M69 52 q6 5 12 0" stroke="#1C1F26" stroke-width="3.2" '
                'fill="none" stroke-linecap="round"/>')
    else:
        eyes = ('<ellipse cx="53" cy="52" rx="6.5" ry="7.5" fill="#11131A"/><ellipse cx="75" cy="52" rx="6.5" ry="7.5" fill="#11131A"/>'
                '<circle cx="55.2" cy="49.4" r="2.4" fill="#fff"/><circle cx="77.2" cy="49.4" r="2.4" fill="#fff"/>')
    edge = 'stroke="#6B7383" stroke-opacity="0.55" stroke-width="2"'
    if pose == "wave":
        right = f'<path d="M101 80 C 112 66, 122 46, 124 30 C 126 24, 118 22, 114 28 C 108 42, 100 60, 94 74 Z" fill="url(#ink)" {edge}/>'
    else:
        right = f'<path d="M100 78 C 112 90, 118 110, 114 124 C 112 128, 106 126, 104 120 C 100 108, 97 96, 95 86 Z" fill="url(#ink)" {edge}/>'
    left = f'<path d="M28 78 C 16 90, 10 110, 14 124 C 16 128, 22 126, 24 120 C 28 108, 31 96, 33 86 Z" fill="url(#ink)" {edge}/>'
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="160" viewBox="0 0 128 160">'
        f'<defs><linearGradient id="ink" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{INK_HI}"/>'
        f'<stop offset="1" stop-color="{INK}"/></linearGradient>'
        f'<radialGradient id="belly" cx="0.45" cy="0.35" r="0.75"><stop offset="0" stop-color="#FFFFFF"/>'
        f'<stop offset="1" stop-color="{BELLY}"/></radialGradient></defs>'
        '<ellipse cx="64" cy="154" rx="36" ry="5" fill="#000" opacity="0.28"/>'
        f'<ellipse cx="49" cy="{lf_y}" rx="14" ry="6.5" fill="{FEET}"/>'
        f'<ellipse cx="79" cy="{rf_y}" rx="14" ry="6.5" fill="{FEET}"/>'
        f'<path d="M64 14 C 93 14, 106 44, 106 82 C 106 124, 89 148, 64 148 C 39 148, 22 124, 22 82 C 22 44, 35 14, 64 14 Z" fill="url(#ink)" {edge}/>'
        # White face (two cheeks meeting under the beak) flowing into the belly.
        '<path d="M64 34 C 70 26, 90 28, 90 50 C 90 62, 84 70, 82 76 C 90 88, 94 104, 92 118 '
        'C 90 134, 78 142, 64 142 C 50 142, 38 134, 36 118 C 34 104, 38 88, 46 76 C 44 70, 38 62, 38 50 '
        'C 38 28, 58 26, 64 34 Z" fill="url(#belly)"/>'
        f'{left}{right}{eyes}'
        f'<path d="M56 61 Q64 57 72 61 Q67 71 64 72 Q61 71 56 61 Z" fill="{BEAK}"/>'
        '<ellipse cx="44" cy="64" rx="5" ry="3" fill="#F7A6A6" opacity="0.45"/>'
        '<ellipse cx="84" cy="64" rx="5" ry="3" fill="#F7A6A6" opacity="0.45"/>'
        f'{mark(55, 96, 18)}'
        '</svg>\n'
    )


PENGUIN_POSES = ("left", "right", "wave", "blink")

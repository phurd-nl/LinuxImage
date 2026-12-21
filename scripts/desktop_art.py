#!/usr/bin/env python3
"""Nextlink artwork for the Windows-style desktop: wallpaper, Start button, Files icon, login logo.

Every picture here is drawn in code, so nothing is copied from Microsoft or a stock library.
The Nextlink mark and wordmark paths are the company's own logo, taken unchanged from
NextApp/frontend/public/assets/Nextlink_logo_wide_dark.svg. The penguin easter egg is
artwork (PNG frames) shipped with imaging/extensions/nextlink-penguin@nextlink.
"""
from __future__ import annotations

GOLD = "#FAA21B"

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

def mark(x: float, y: float, size: float, fill: str = GOLD, extra: str = "") -> str:
    s = size / MARK_SIZE
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" fill="{fill}" {extra}>{MARK_PATHS}</g>'


def wordmark(x: float, y: float, width: float, gold: str = GOLD, link: str = "#FFFFFF", opacity: float = 1) -> str:
    s = width / WORDMARK_W
    return (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" opacity="{opacity}">'
            f'<g fill="{gold}">{MARK_PATHS}{WORDMARK_GOLD}</g><g fill="{link}">{WORDMARK_LINK}</g></g>')


def nextdesk_wordmark(dark: bool) -> str:
    """Centered NextDesk lockup. Custom lettering based on the supplied reference."""
    white = "#F4F8FF" if dark else "#102744"
    gold = GOLD if dark else "#C66700"
    e = "M4 11H18C19 4 15 0 9 0C3 0 0 4 0 9.5S4 19 10 19Q15 19 18 16L15 13Q10 17 6 14Q5 13 4 11ZM5 8Q5 4 9 4T14 8Z"
    return (f'<g id="NextDesk" transform="translate(1570 1002) scale(4)" fill-rule="evenodd">'
            f'{mark(0, 0, 39, gold)}<g fill="{gold}">'
            f'<path transform="translate(42 14)" d="{e}"/>'
            '<path d="M61 14H67L71 20L75 14H81L74 23L81 33H75L71 27L67 33H61L68 23Z"/>'
            '<path d="M84 9H89V14H94V18H89V26Q89 30 94 28V32Q84 35 84 27V18H81V14H84Z"/></g>'
            f'<g fill="{white}"><path d="M96 8H105C122 8 122 33 105 33H96ZM101 13V28H105C115 28 115 13 105 13Z"/>'
            f'<path transform="translate(119 14)" d="{e}"/>'
            '<path d="M154 16L152 20C145 15 140 20 147 21C160 23 154 39 138 31L140 27C148 32 154 27 146 25C132 22 140 8 154 16Z"/>'
            '<path d="M157 8H162V22L169 14H175L167 23L175 33H169L163.5 26L162 28V33H157Z"/></g></g>')


def wallpaper_svg(dark: bool = True, branded: bool = True) -> str:
    """Native UHD artwork. Draw the digits as strokes to avoid font dependencies."""
    from random import Random
    rng = Random(41027)
    base, mid, peak = ("#040911", "#06182F", "#09517B") if dark else ("#F5FAFF", "#D9EBFF", "#83C4EB")
    colors = ("#086CF9", "#099FFA", "#1ACFFF", "#8DEBFF") if dark else ("#225CB8", "#238AC5", "#0874A8", "#FFFFFF")
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">
<defs>
<radialGradient id="sky" cx=".91" cy=".46" r=".78">
<stop stop-color="{peak}"/><stop offset=".48" stop-color="{mid}"/><stop offset="1" stop-color="{base}"/>
</radialGradient>
<radialGradient id="beam"><stop stop-color="{colors[3]}"/><stop offset=".09" stop-color="{colors[2]}" stop-opacity=".8"/>
<stop offset=".38" stop-color="{colors[1]}" stop-opacity=".35"/><stop offset="1" stop-color="{colors[0]}" stop-opacity="0"/></radialGradient>
<radialGradient id="shade"><stop stop-color="{base}"/><stop offset=".43" stop-color="{base}" stop-opacity=".94"/>
<stop offset="1" stop-color="{base}" stop-opacity="0"/></radialGradient>
<filter id="depth" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="5"/></filter>
</defs><rect width="3840" height="2160" fill="url(#sky)"/>''']

    def light(x, y, w, h, opacity):
        out.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w:.1f}" ry="{h:.1f}" fill="url(#beam)" opacity="{opacity:.2f}"/>')

    # Project streams on three receding planes. Offset their horizons and depth of field.
    for layer, (scale, opacity, horizon) in enumerate(((.57, .48, 940), (1, .96, 1060), (1.7, .45, 1130))):
        if layer != 1:
            out.append('<g filter="url(#depth)">')
        for row in range(-23, 24):
            angle = (row + rng.random() * .34) * 55 * scale
            strength = rng.uniform(.23, 1) * opacity
            x = rng.uniform(1430, 3010) + (540 if layer == 2 else 0)
            while x < 3900:
                depth = (x - 700) / 3000
                y = horizon + angle * depth - 165 * depth ** 2
                size = 30 * scale * depth
                slope = (angle - 330 * depth) / 3000
                count = rng.randint(4, 21)
                alpha = min(1, strength * rng.uniform(.4, 1.65) * depth ** 1.4)
                color = rng.choice(colors)
                if -80 < y < 2240:
                    digits = []
                    for i in range(count):
                        n = i * .77
                        if rng.random() < .5:
                            digits.append(f'M{n:.2f} .24l.25-.21V1')
                        else:
                            digits.append(f'M{n:.2f} .24a.22 .24 0 0 1 .44 0v.52a.22 .24 0 0 1-.44 0Z')
                    out.append(f'<path transform="matrix({size:.2f} {slope*size:.2f} 0 {size:.2f} {x:.1f} {y:.1f})" '
                               f'opacity="{alpha:.2f}" stroke="{color}" fill="none" stroke-width=".115" d="{"".join(digits)}"/>')
                x += (count * .77 + rng.uniform(1, 8)) * size
        if layer != 1:
            out.append('</g>')

    for _ in range(140):
        x = rng.uniform(1480, 4150)
        y = rng.gauss(1040, 365)
        w = rng.uniform(70, 960)
        a = rng.random() * .35 * (x / 3840) ** 2
        light(x, y, w, rng.uniform(1, 13), a)
    for x, y, w in ((3030, 748, 1120), (3660, 1060, 1510), (2750, 1310, 1180), (1990, 888, 940), (1190, 1092, 760)):
        light(x, y, w, 90, .3)
        light(x, y, w, 7, .86)
        light(x, y, 140, 38, .88)
        light(x, y, 80, 5, 1)
    for _ in range(700):
        x, y = rng.triangular(800, 4050, 3700), rng.gauss(1010, 506)
        light(x, y, rng.uniform(2, 12), rng.uniform(2, 10), rng.random() * .63)
    out.append('<ellipse cx="1920" cy="1080" rx="990" ry="415" fill="url(#shade)"/>')
    if branded:
        out.append(nextdesk_wordmark(dark))
    return "".join(out) + "</svg>\n"


def start_icon_svg() -> str:
    """Nine rounded tiles, aligned to whole pixels at 30 px."""
    tiles = "".join(
        f'<rect x="{3+9*col}" y="{3+9*row}" width="6" height="6" rx="1.5" fill="{color}"/>'
        for row, color in enumerate(("#80D9FF", "#42B6FF", "#2595FA"))
        for col in range(3)
    )
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30" viewBox="0 0 30 30">{tiles}</svg>\n'


def folder_svg() -> str:
    """A gold file folder with a blue tab and a visible sheet of paper."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">
  <defs>
    <linearGradient id="paper" x2="0" y2="1">
      <stop stop-color="#FFE481"/><stop offset="1" stop-color="#FFBC35"/>
    </linearGradient>
  </defs>
  <path fill="#E99418" d="M2 11q0-4 4-4h11l6 5h19q4 0 4 4v21q0 4-4 4H6q-4 0-4-4Z"/>
  <rect x="6" y="15" width="36" height="18" rx="2" fill="#FFFDF6"/>
  <path fill="url(#paper)" d="M2 20h18l5-3h21v20q0 4-4 4H6q-4 0-4-4Z"/>
  <rect x="27" y="32" width="14" height="5" rx="1.5" fill="#1378CE"/>
</svg>
"""


def login_logo_svg() -> str:
    """Login screen logo: the wide logo for dark backgrounds (gold, LINK in white)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WORDMARK_W}" height="{WORDMARK_H}" '
            f'viewBox="0 0 {WORDMARK_W} {WORDMARK_H}">{wordmark(0, 0, WORDMARK_W)}</svg>\n')

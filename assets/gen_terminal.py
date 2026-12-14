#!/usr/bin/env python3
# Genera assets/terminal.svg: una terminal que escribe "fastfetch" y pinta el avatar en ASCII
# Uso: python3 assets/gen_terminal.py AVATAR.jpg [--static]
# --static: sin animaciones (para ver el resultado final con rsvg-convert)
import base64
import subprocess
import sys
from html import escape
from pathlib import Path

COLS, ROWS = 62, 30
# zona del avatar que se recorta (x, y, ancho, alto) sobre la imagen de 1000x1000
CROP = (140, 70, 720, 740)
RAMP = " .:-=+*#%@"

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace"
ART_SIZE, ART_LINE = 8.2, 10
TXT_SIZE, TXT_LINE = 14, 23
CHAR_W = 0.61  # ancho de un caracter en em (casi todas las monoespaciadas rondan 0.6)

BG, BAR, FG, DIM = "#0e0b16", "#1a1526", "#e6e1f0", "#7d7494"
PURPLE, GREEN = "#c084fc", "#a3e635"

W, H = 800, 490
PAD = 26
TOP = 38  # alto de la barra de titulo

INFO = [
    ("title", "alfredo@avocado911"),
    ("rule", "-" * 18),
    ("Study", "Software Engineering (Cybersec) @ U-tad"),
    ("Focus", "pentesting · malware development"),
    ("Also", "software development · malware analysis"),
    ("Langs", "C · C++ · Java · Python"),
    ("Cloud", "AWS (EC2 · Lambda · RDS · S3)"),
    ("Certs", "eJPT ✓ · CPTS (in progress)"),
    ("OS", "Arch Linux · Hyprland"),
    ("Editor", "Neovim · zsh"),
    ("Web", "alfredomunoz.pages.dev"),
    ("colors", ""),
]
PALETTE = ["#1a1526", "#f87171", GREEN, "#facc15", "#60a5fa", PURPLE, "#22d3ee", FG]


def read_pixels(path):
    # ffmpeg recorta, escala a COLSxROWS y saca los pixeles en crudo (rgb24)
    x, y, w, h = CROP
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path,
         "-vf", f"crop={w}:{h}:{x}:{y},scale={COLS}:{ROWS}:flags=area",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        check=True, capture_output=True).stdout
    return [[raw[(r * COLS + c) * 3:(r * COLS + c) * 3 + 3] for c in range(COLS)] for r in range(ROWS)]


def lum_of(px):
    r, g, b = px
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def to_cell(px, lo, hi):
    r, g, b = px
    # estira el contraste entre los percentiles lo y hi y aclara los medios (gamma)
    level = min(1.0, max(0.0, (lum_of(px) - lo) / (hi - lo))) ** 0.75
    if level < 0.12:
        level = 0.0  # el fondo casi negro se queda en espacio
    ch = RAMP[min(len(RAMP) - 1, int(level * (len(RAMP) - 1) + 0.5))]
    # color del pixel aclarado para que se lea sobre fondo oscuro, redondeado para repetir colores
    top = max(r, g, b, 1)
    k = min(255 / top, 3.0)
    rgb = [min(255, int(v * k * 0.95)) // 16 * 16 for v in (r, g, b)]
    return ch, "#%02x%02x%02x" % tuple(rgb)


def photo_b64(path, size):
    # el avatar reducido a size x size en jpg, para meterlo dentro del svg (GitHub no deja cargar urls externas)
    jpg = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={size}:{size}:flags=lanczos",
         "-q:v", "4", "-f", "mjpeg", "-"], check=True, capture_output=True).stdout
    return base64.b64encode(jpg).decode()


def art_rows(path):
    pixels = read_pixels(path)
    lums = sorted(lum_of(px) for line in pixels for px in line)
    lo, hi = lums[len(lums) * 30 // 100], lums[len(lums) * 99 // 100]
    rows = []
    for line in pixels:
        spans, run_color, run = [], None, ""
        for px in line:
            ch, color = to_cell(px, lo, hi)
            if ch == " ":
                color = run_color  # los espacios no cambian de color: menos tspans
            if color != run_color and run:
                spans.append((run_color, run))
                run = ""
            run_color = color
            run += ch
        if run:
            spans.append((run_color, run))
        rows.append("".join(
            f'<tspan fill="{c}">{escape(t)}</tspan>' if c else escape(t) for c, t in spans))
    return rows


class Svg:
    def __init__(self, static):
        self.static = static
        self.parts = []
        self.clip_id = 0

    def add(self, s):
        self.parts.append(s)

    def show(self, begin):
        # aparece de golpe en el segundo indicado
        if self.static:
            return ""
        return (f'<set attributeName="opacity" to="1" begin="{begin:.2f}s" fill="freeze"/>')

    def hidden(self):
        return "" if self.static else ' opacity="0"'

    def typed(self, x, y, text, begin, speed=0.075, size=TXT_SIZE, fill=FG):
        # texto que se escribe letra a letra: un clip que crece de caracter en caracter
        n = len(text)
        cw = size * CHAR_W
        body = f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}">{escape(text)}</text>'
        if self.static:
            self.add(body)
            return begin
        self.clip_id += 1
        cid = f"t{self.clip_id}"
        widths = ";".join(f"{i * cw:.1f}" for i in range(n + 1))
        dur = n * speed
        self.add(
            f'<clipPath id="{cid}"><rect x="{x}" y="{y - size}" height="{size * 1.5}" width="0">'
            f'<animate attributeName="width" values="{widths}" calcMode="discrete" '
            f'begin="{begin:.2f}s" dur="{dur:.2f}s" fill="freeze"/></rect></clipPath>'
            f'<g clip-path="url(#{cid})">{body}</g>')
        return begin + dur


def prompt(svg, x, y, begin):
    svg.add(f'<g{svg.hidden()}>{svg.show(begin)}'
            f'<text x="{x}" y="{y}" font-size="{TXT_SIZE}"><tspan fill="{PURPLE}">~</tspan>'
            f'<tspan fill="{GREEN}"> ❯</tspan></text></g>')
    return x + TXT_SIZE * CHAR_W * 4


def build(path, static):
    svg = Svg(static)
    svg.add(f'<rect width="{W}" height="{H}" rx="12" fill="{BG}" stroke="#2e2440"/>')
    svg.add(f'<path d="M0 12a12 12 0 0 1 12-12h{W - 24}a12 12 0 0 1 12 12v{TOP - 12}H0z" fill="{BAR}"/>')
    for i, c in enumerate(("#f87171", "#facc15", GREEN)):
        svg.add(f'<circle cx="{22 + i * 20}" cy="{TOP / 2}" r="6" fill="{c}"/>')
    svg.add(f'<text x="{W / 2}" y="{TOP / 2 + 5}" font-size="13" fill="{DIM}" '
            f'text-anchor="middle">avocado911@arch: ~</text>')

    t = 0.4
    y = TOP + 32
    x = prompt(svg, PAD, y, t)
    t = svg.typed(x, y, "fastfetch", t + 0.3)

    # avatar en ASCII, fila a fila
    t += 0.25
    art_top = y + 22
    rows = art_rows(path)
    box_w = COLS * ART_SIZE * CHAR_W
    box_h = ROWS * ART_LINE
    side = min(box_w, box_h)
    px, py = PAD + (box_w - side) / 2, art_top - ART_SIZE + (box_h - side) / 2
    scan_t = t + ROWS * 0.035 + 0.3  # cuando acaba el ascii empieza el escaner
    scan_d = 1.4
    art = "".join(f'<text x="{PAD}" y="{art_top + i * ART_LINE}" font-size="{ART_SIZE}" '
                  f'xml:space="preserve"{svg.hidden()}>{svg.show(t + i * 0.035)}{row}</text>'
                  for i, row in enumerate(rows))
    if not static:
        # el ascii se apaga a medida que pasa el escaner
        art = (f'<g>{art}<animate attributeName="opacity" values="1;0" begin="{scan_t + scan_d * 0.6:.2f}s" '
               f'dur="0.6s" fill="freeze"/></g>')
        svg.add(art)
    img = (f'<image x="{px:.1f}" y="{py:.1f}" width="{side:.1f}" height="{side:.1f}" '
           f'href="data:image/jpeg;base64,{photo_b64(path, 300)}" clip-path="url(#round)"/>')
    svg.add(f'<clipPath id="round"><circle cx="{px + side / 2:.1f}" cy="{py + side / 2:.1f}" r="{side / 2:.1f}"/></clipPath>')
    if static:
        svg.add(img)
    else:
        # la foto se descubre de arriba abajo con una linea morada delante
        svg.add(f'<clipPath id="scan"><rect x="{px:.1f}" y="{py:.1f}" width="{side:.1f}" height="0">'
                f'<animate attributeName="height" from="0" to="{side:.1f}" begin="{scan_t:.2f}s" '
                f'dur="{scan_d}s" fill="freeze"/></rect></clipPath>'
                f'<g clip-path="url(#scan)">{img}</g>'
                f'<rect x="{px - 10:.1f}" width="{side + 20:.1f}" height="2" fill="{PURPLE}" opacity="0">'
                f'<set attributeName="opacity" to="0.9" begin="{scan_t:.2f}s"/>'
                f'<animate attributeName="y" from="{py:.1f}" to="{py + side:.1f}" begin="{scan_t:.2f}s" '
                f'dur="{scan_d}s" fill="freeze"/>'
                f'<set attributeName="opacity" to="0" begin="{scan_t + scan_d:.2f}s"/></rect>')

    # columna de datos, linea a linea
    ix = PAD + COLS * ART_SIZE * CHAR_W + 34
    iy = art_top + 8
    for i, (key, val) in enumerate(INFO):
        ly = iy + i * TXT_LINE
        if key == "title":
            inner = (f'<text x="{ix}" y="{ly}" font-size="{TXT_SIZE}" font-weight="bold">'
                     f'<tspan fill="{GREEN}">alfredo</tspan><tspan fill="{FG}">@</tspan>'
                     f'<tspan fill="{PURPLE}">avocado911</tspan></text>')
        elif key == "rule":
            inner = f'<text x="{ix}" y="{ly}" font-size="{TXT_SIZE}" fill="{DIM}">{val}</text>'
        elif key == "colors":
            inner = "".join(f'<rect x="{ix + j * 26}" y="{ly - 12}" width="26" height="16" fill="{c}"/>'
                            for j, c in enumerate(PALETTE))
        else:
            inner = (f'<text x="{ix}" y="{ly}" font-size="{TXT_SIZE}">'
                     f'<tspan fill="{PURPLE}" font-weight="bold">{key}</tspan>'
                     f'<tspan fill="{FG}">: {escape(val)}</tspan></text>')
        svg.add(f'<g{svg.hidden()}>{svg.show(t + 0.1 + i * 0.13)}{inner}</g>')
    t += 0.1 + len(INFO) * 0.13

    # segundo comando y la frase
    y = art_top + ROWS * ART_LINE + 22
    t += 0.5
    x = prompt(svg, PAD, y, t)
    t = svg.typed(x, y, "cat mission.txt", t + 0.4)
    y += TXT_LINE
    t += 0.3
    svg.add(f'<g{svg.hidden()}>{svg.show(t)}<text x="{PAD}" y="{y}" font-size="{TXT_SIZE}" fill="{FG}">'
            f'I write malware to understand it.</text></g>')

    # prompt final con cursor parpadeando
    y += TXT_LINE
    t += 0.4
    x = prompt(svg, PAD, y, t)
    blink = "" if static else (f'<animate attributeName="opacity" values="1;0" calcMode="discrete" '
                               f'dur="1.1s" begin="{t:.2f}s" repeatCount="indefinite"/>')
    svg.add(f'<g{svg.hidden()}>{svg.show(t)}<rect x="{x}" y="{y - TXT_SIZE + 2}" width="{TXT_SIZE * CHAR_W:.1f}" '
            f'height="{TXT_SIZE + 2}" fill="{GREEN}">{blink}</rect></g>')

    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'font-family="{FONT}" role="img" aria-label="Terminal running fastfetch: Alfredo Muñoz, '
            f'Software Engineering (Cybersecurity) student focused on pentesting and malware development">')
    return head + "".join(svg.parts) + "</svg>\n"


if __name__ == "__main__":
    avatar = sys.argv[1]
    static = "--static" in sys.argv
    out = Path(__file__).with_name("terminal-static.svg" if static else "terminal.svg")
    out.write_text(build(avatar, static), encoding="utf-8")
    print(out, out.stat().st_size, "bytes")

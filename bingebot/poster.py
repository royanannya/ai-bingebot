"""Poster generation: the model designs it, our code draws it.
Bedrock no longer has an image model we can rely on, so a text model acts as art director.
It returns a small JSON design (two colours, an accent colour, a motif and a tagline).
We validate that JSON and draw an SVG poster ourselves. The result needs no image library,
so it also runs inside Lambda. The title is drawn by code, never by the model.
"""
import colorsys
import hashlib
import logging
import math
import random
import re
from xml.sax.saxutils import escape
from . import llm, structured
log = logging.getLogger(__name__)
MIME = "image/svg+xml"
EXTENSION = "svg"
WIDTH, HEIGHT = 768, 1152
MOTIFS = ("circles", "stripes", "rays", "waves", "grid", "stars", "mountains", "diamonds")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DESIGN_SYSTEM = (
    "You are the art director for a streaming poster. Given a title's genres, mood and synopsis, "
    "reply with ONLY a JSON object, no markdown, in exactly this shape:\n"
    '{"top": "#RRGGBB", "bottom": "#RRGGBB", "accent": "#RRGGBB", '
    f'"motif": "<one of: {", ".join(MOTIFS)}>", "tagline": "<at most 8 words>"}}\n'
    "top and bottom are the background gradient colours. accent is a contrasting colour for the shapes. "
    "Choose colours that match the mood. The tagline must not contain spoilers or the title."
)
# Used when the model's reply is unusable: a calm default, tinted by the first matching genre.
_GENRE_HUES = {"comedy": 45, "romance": 340, "crime": 0, "thriller": 210, "drama": 270, "sci-fi": 190,
               "science fiction": 190, "fantasy": 280, "animation": 150, "action": 15, "horror": 300,
               "documentary": 120, "history": 30, "music": 320, "family": 90}
def _hex(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h / 360, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
def default_design(show):
    genres = str(show.get("genres", "")).lower()
    hue = next((h for g, h in _GENRE_HUES.items() if g in genres), 250)
    return {"top": _hex(hue, 0.65, 0.35), "bottom": _hex((hue + 30) % 360, 0.8, 0.12),
            "accent": _hex((hue + 160) % 360, 0.55, 0.95), "motif": "circles", "tagline": ""}
def validate_design(data, title=""):
    """Check the model's JSON and return a safe design dict. Raises ValueError if it is unusable."""
    if not isinstance(data, dict):
        raise ValueError("design must be a JSON object")
    out = {}
    for key in ("top", "bottom", "accent"):
        value = str(data.get(key, "")).strip()
        if not _HEX.match(value):
            raise ValueError(f"{key} must be a #RRGGBB colour")
        out[key] = value.lower()
    motif = str(data.get("motif", "")).strip().lower()
    if motif not in MOTIFS:
        raise ValueError(f"motif must be one of {MOTIFS}")
    out["motif"] = motif
    tagline = " ".join(str(data.get("tagline", "")).split())[:60]
    if title and title.lower() in tagline.lower():
        tagline = ""
    out["tagline"] = tagline
    return out
def design_for(show, guardrail=None):
    """Ask the model for a design. Falls back to a genre-based default if its reply is unusable.
    Returns (design, source) where source is 'model' or 'default'.
    """
    prompt = (f"Title: {show['title']}\nGenres: {show['genres']}\nMood: {show['moods']}\n"
              f"Synopsis: {show['synopsis']}")[:1500]
    try:
        reply = llm.chat(prompt, system=DESIGN_SYSTEM, temperature=0.8, max_tokens=200, guardrail=guardrail)
        if reply.blocked:
            raise ValueError("blocked by guardrail")
        return validate_design(structured.parse_json(reply.text), show["title"]), "model"
    except ValueError as e:  # includes bad JSON
        log.warning("poster design unusable, using the default: %s", e)
        return default_design(show), "default"
def _luminance(color):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
def _wrap(title, width=13, max_lines=3):
    lines, line = [], ""
    for word in title.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines - 1] + [" ".join(lines[max_lines - 1:])]
    return lines
def _motif(name, accent, rng):
    a = f'fill="{accent}"'
    s = f'fill="none" stroke="{accent}"'
    cx, cy = WIDTH / 2, 700
    if name == "circles":
        return "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" {s} stroke-width="6" opacity="0.35"/>' for r in range(60, 560, 70))
    if name == "stripes":
        return "".join(f'<polygon points="{x},0 {x + 70},0 {x - 500},{HEIGHT} {x - 570},{HEIGHT}" {a} opacity="0.18"/>'
                       for x in range(200, WIDTH + 900, 170))
    if name == "rays":
        return "".join(f'<line x1="{cx}" y1="{cy}" x2="{cx + 1000 * math.cos(math.radians(d)):.0f}" '
                       f'y2="{cy + 1000 * math.sin(math.radians(d)):.0f}" stroke="{accent}" stroke-width="10" opacity="0.25"/>'
                       for d in range(0, 360, 20))
    if name == "waves":
        out = []
        for i, y in enumerate(range(560, 1100, 70)):
            out.append(f'<path d="M0 {y} Q 192 {y - 60} 384 {y} T 768 {y}" {s} stroke-width="8" opacity="{0.45 - i * 0.04:.2f}"/>')
        return "".join(out)
    if name == "grid":
        v = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="{HEIGHT}" stroke="{accent}" stroke-width="2" opacity="0.2"/>' for x in range(0, WIDTH + 1, 64))
        h = "".join(f'<line x1="0" y1="{y}" x2="{WIDTH}" y2="{y}" stroke="{accent}" stroke-width="2" opacity="0.2"/>' for y in range(0, HEIGHT + 1, 64))
        return v + h
    if name == "stars":
        return "".join(f'<circle cx="{rng.randint(20, WIDTH - 20)}" cy="{rng.randint(20, HEIGHT - 20)}" '
                       f'r="{rng.choice((2, 3, 4, 6))}" {a} opacity="{rng.uniform(0.3, 0.9):.2f}"/>' for _ in range(90))
    if name == "mountains":
        out = []
        for i, base in enumerate((760, 860, 960)):
            pts = [(0, HEIGHT)]
            x = 0
            while x <= WIDTH + 120:
                pts.append((x, base - rng.randint(0, 170)))
                x += rng.randint(90, 150)
            pts.append((WIDTH, HEIGHT))
            out.append('<polygon points="' + " ".join(f"{x},{y}" for x, y in pts) + f'" {a} opacity="{0.14 + i * 0.1:.2f}"/>')
        return "".join(out)
    # diamonds
    return "".join(f'<rect x="{cx - r / 2}" y="{cy - r / 2}" width="{r}" height="{r}" {s} stroke-width="6" opacity="0.35" '
                   f'transform="rotate(45 {cx} {cy})"/>' for r in range(80, 700, 90))
def render_svg(show, design):
    """Draw the poster. Every piece of text is XML-escaped, and colours and motif were validated."""
    title = str(show["title"])
    top, bottom, accent = design["top"], design["bottom"], design["accent"]
    ink = "#ffffff" if (_luminance(top) + _luminance(bottom)) / 2 < 0.55 else "#111111"
    rng = random.Random(int(hashlib.sha256(title.encode()).hexdigest()[:8], 16))
    lines = _wrap(title)
    size = 96 if max(map(len, lines)) <= 9 else 80 if max(map(len, lines)) <= 11 else 68
    kind = "Movie" if show.get("kind") == "movie" else "Series"
    meta = " · ".join(str(x) for x in (show.get("year"), show.get("language"), kind) if x)
    title_svg = "".join(
        f'<text x="{WIDTH / 2}" y="{170 + i * (size + 10)}" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" '
        f'font-weight="800" font-size="{size}" fill="{ink}" stroke="#000" stroke-opacity="0.25" stroke-width="2">{escape(line)}</text>'
        for i, line in enumerate(lines))
    tagline = design.get("tagline", "")
    tag_svg = (f'<text x="{WIDTH / 2}" y="1030" text-anchor="middle" font-family="Georgia, serif" font-style="italic" '
               f'font-size="34" fill="{ink}">{escape(tagline)}</text>') if tagline else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">'
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="url(#bg)"/>'
        f'{_motif(design["motif"], accent, rng)}'
        f'<rect x="24" y="24" width="{WIDTH - 48}" height="{HEIGHT - 48}" fill="none" stroke="{accent}" stroke-width="3" opacity="0.7"/>'
        f'{title_svg}{tag_svg}'
        f'<text x="{WIDTH / 2}" y="1090" text-anchor="middle" font-family="Helvetica, Arial, sans-serif" '
        f'font-size="24" letter-spacing="3" fill="{ink}" opacity="0.8">{escape(meta.upper())}</text>'
        f'</svg>')
def generate(show, guardrail=None, return_design=False):
    """Return the poster as SVG bytes (MIME says so). With return_design=True returns (bytes, design, source)."""
    design, source = design_for(show, guardrail)
    svg = render_svg(show, design).encode("utf-8")
    return (svg, design, source) if return_design else svg

"""Level 7: Poster drop with Amazon Nova Canvas.

Run:  python -m level7_poster.poster_demo "Panchayat"
Saves output/poster_<title>.png. The title is drawn by us (Pillow), not by the model.
"""
import sys

from bingebot import catalogue, config, poster


def overlay_title(png_bytes, title, out_path):
    import io

    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=64)
    except TypeError:  # old Pillow
        font = ImageFont.load_default()
    w = draw.textlength(title, font=font)
    x = max(20, (img.width - w) / 2)
    draw.text((x + 3, 63), title, font=font, fill="black")
    draw.text((x, 60), title, font=font, fill="white")
    img.save(out_path)


def main():
    title = " ".join(sys.argv[1:]) or "Panchayat"
    show = catalogue.lookup(title)  # live TMDB lookup when TMDB_API_KEY is set
    if not show:
        sys.exit(f"'{title}' was not found (exact title needed)")
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    png = poster.generate(show)
    safe = "".join(c if c.isalnum() else "_" for c in show["title"])
    out = config.OUTPUT_DIR / f"poster_{safe}.png"
    try:
        overlay_title(png, show["title"], out)
    except ImportError:
        out.write_bytes(png)
    print("Saved", out)


if __name__ == "__main__":
    main()

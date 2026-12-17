"""Make a QR code for the live site. Usage: python3 scripts/make_qr.py [url]"""
import sys
from pathlib import Path

import qrcode

root = Path(__file__).resolve().parent.parent
url = sys.argv[1] if len(sys.argv) > 1 else (root / ".site_url").read_text().strip()
out = root / "output"
out.mkdir(exist_ok=True)
qrcode.make(url).save(out / "bingebot_qr.png")
print(f"Saved {out / 'bingebot_qr.png'} for {url}")

"""Render the app's existing header mark as flat cream/brown install icons.

The header's own vector shapes are the source of truth. No external font,
stock image or network request is required, and the maskable mark is inside
the Android safe circle. Regenerate via the project's Playwright Chromium.
"""
from pathlib import Path
import re
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "icons"
header = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
match = re.search(r'<svg class="logo"[^>]*>(.*?)</svg>', header, re.S)
if match is None:
    raise ValueError("Expected the existing app header logo")
mark = match.group(1)


def svg(maskable: bool, apple: bool = False) -> str:
    scale = 7.2 if maskable and not apple else 8.0
    offset = (512 - 40 * scale) / 2
    rx = 0 if maskable or apple else 112
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="{rx}" fill="#EEE3D1"/>
<g transform="translate({offset} {offset}) scale({scale})" color="#56351F">
{mark}
</g>
</svg>'''


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, size, mask, apple in [
            ("icon-192.png", 192, False, False),
            ("icon-512.png", 512, False, False),
            ("icon-maskable-512.png", 512, True, False),
            ("icon-maskable-192.png", 192, True, False),
            ("apple-touch-icon.png", 180, False, True),
        ]:
            page = b.new_page(viewport={"width": size, "height": size})
            page.set_content(
                '<body style="margin:0;background:transparent">'
                + svg(mask, apple).replace("<svg ", f"<svg width={size} height={size} ", 1)
                + "</body>"
            )
            page.screenshot(path=str(OUT / name), omit_background=not (mask or apple),
                            clip={"x": 0, "y": 0, "width": size, "height": size})
            page.close()
        (OUT / "icon.svg").write_text(svg(False) + "\n", encoding="utf-8")
        b.close()
    print("icons written to", OUT)

"""Adds the iPhone Home Screen name, icon and full-screen tags to Streamlit's page.

Runs once per deploy, after `pip install`. Safe to run more than once.
"""
import json
import shutil
import sys
from pathlib import Path

NAME = "Crypto Wealth"
HERE = Path(__file__).resolve().parent
MARK = "<!-- ios-home-screen -->"
TAGS = f"""{MARK}
<link rel="apple-touch-icon" sizes="180x180" href="/icon-180.png">
<link rel="manifest" href="/app-manifest.json">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{NAME}">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="theme-color" content="#0B1120">
"""
MANIFEST = {
    "name": "Crypto Wealth Intelligence", "short_name": NAME, "id": "/", "start_url": "/", "scope": "/",
    "display": "standalone", "background_color": "#0B1120", "theme_color": "#0B1120",
    "icons": [{"src": f"/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png"} for n in (192, 512)],
}


def install(static: Path) -> None:
    index = static / "index.html"
    html = index.read_text(encoding="utf-8")
    if "</head>" not in html:
        raise SystemExit(f"No </head> in {index}; Streamlit's page layout has changed.")
    for n in (180, 192, 512):
        shutil.copyfile(HERE / f"icon-{n}.png", static / f"icon-{n}.png")
    (static / "app-manifest.json").write_text(json.dumps(MANIFEST, indent=2), encoding="utf-8")
    if MARK not in html:
        index.write_text(html.replace("</head>", TAGS + "</head>", 1), encoding="utf-8")
    print(f"iPhone setup added to {index}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        install(Path(sys.argv[1]))
    else:
        import streamlit
        install(Path(streamlit.__file__).resolve().parent / "static")

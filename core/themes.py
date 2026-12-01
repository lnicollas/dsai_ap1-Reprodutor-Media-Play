"""Visual themes, font scale and reduced motion; contrast is checked with the WCAG formula."""

from pathlib import Path
import re

from core.i18n import N_

ROOT = Path(__file__).resolve().parents[1]
THEMES = {
    "classic": {"label": N_("Clássico"), "file": None,
                "player": {"bg": "#112337", "fg": "#ecf6ff", "button": "#214767", "accent": "#76baff"}},
    "dark": {"label": N_("Escuro"), "file": "dark.css",
             "player": {"bg": "#1a1d24", "fg": "#eceff4", "button": "#252a33", "accent": "#5fa8ff"}},
    "light": {"label": N_("Claro"), "file": "light.css",
              "player": {"bg": "#ffffff", "fg": "#1b1f24", "button": "#e8ecf2", "accent": "#0b5cad"}},
    "contrast": {"label": N_("Alto contraste"), "file": "contrast.css",
                 "player": {"bg": "#000000", "fg": "#ffffff", "button": "#000000", "accent": "#ffff00"}},
    "sepia": {"label": N_("Sépia"), "file": "sepia.css",
              "player": {"bg": "#fbf5e6", "fg": "#3b2f1e", "button": "#efe3c6", "accent": "#8a4b14"}},
}
FONT_SCALES = (90, 100, 115, 130)


def _channel(value):
    value /= 255
    return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4


def luminance(color):
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", color)
    if not match:
        raise ValueError("Cor inválida.")
    red, green, blue = (int(match.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast(first, second):
    """WCAG 2 contrast ratio between two #rrggbb colors (1 to 21)."""
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def theme_colors(path):
    """--wmp-* variables declared in a theme stylesheet."""
    text = Path(path).read_text(encoding="utf-8")
    return dict(re.findall(r"--wmp-([a-z-]+):\s*(#[0-9a-fA-F]{6});", text))


def stylesheet(theme="classic", font_scale=100, reduce_motion=False):
    """Extra CSS for the chosen preferences (empty for the defaults)."""
    if theme not in THEMES:
        raise ValueError("Tema inválido.")
    if font_scale not in FONT_SCALES:
        raise ValueError("Tamanho de fonte inválido.")
    parts = []
    if THEMES[theme]["file"]:
        parts.append((ROOT / "assets" / "themes" / THEMES[theme]["file"]).read_text(encoding="utf-8"))
    if font_scale != 100:
        parts.append(f".stApp {{ font-size: {font_scale}% !important; }}\n"
                     f".stApp p, .stApp label, .stApp button, .stApp input {{ font-size: {font_scale / 100:.2f}rem !important; }}")
    if reduce_motion:
        parts.append("*, *::before, *::after { animation: none !important; transition: none !important; "
                     "scroll-behavior: auto !important; }\n.wmp-equalizer { display: none !important; }")
    return "\n".join(parts)


def player_theme(theme="classic"):
    return dict(THEMES.get(theme, THEMES["classic"])["player"])

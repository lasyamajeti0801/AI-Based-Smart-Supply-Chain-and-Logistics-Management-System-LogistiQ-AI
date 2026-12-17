"""SKU generation, EAN-13 barcode validation, and SVG label rendering."""

from __future__ import annotations

import re
import secrets
from xml.sax.saxutils import escape


def compute_ean13_check_digit(base12: str) -> str:
    """Compute the EAN-13 check digit for a 12-digit numeric string."""
    if not re.fullmatch(r"\d{12}", base12):
        raise ValueError("EAN-13 base must be exactly 12 digits.")
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(base12))
    return str((10 - (total % 10)) % 10)


def validate_ean13(barcode: str) -> bool:
    """Return True if barcode is a valid 13-digit EAN-13 code."""
    if not re.fullmatch(r"\d{13}", barcode):
        return False
    return compute_ean13_check_digit(barcode[:12]) == barcode[12]


def generate_ean13_barcode(prefix: str = "890") -> str:
    """Generate a valid random EAN-13 barcode with the given 3-digit prefix."""
    if not re.fullmatch(r"\d{3}", prefix):
        prefix = "890"
    body = "".join(str(secrets.randbelow(10)) for _ in range(9))
    base12 = f"{prefix}{body}"
    return f"{base12}{compute_ean13_check_digit(base12)}"


def generate_sku(category_code: str = "GEN", name: str = "ITEM") -> str:
    """Generate a clean uppercase SKU string."""
    cat_slug = re.sub(r"[^A-Z0-9]", "", category_code.upper())[:4] or "GEN"
    name_slug = re.sub(r"[^A-Z0-9]", "", name.upper())[:4] or "ITEM"
    suffix = secrets.token_hex(2).upper()
    return f"{cat_slug}-{name_slug}-{suffix}"


def render_barcode_svg(code: str, label: str = "") -> str:
    """Render a deterministic SVG barcode label suitable for thermal/browser printing."""
    bars: list[str] = []
    x = 12
    for ch in code:
        val = ord(ch)
        for bit in range(7):
            width = 2 if (val >> bit) & 1 else 1
            if bit % 2 == 0:
                bars.append(f'<rect x="{x}" y="10" width="{width}" height="48" fill="#0f172a" />')
            x += width + 1
    svg_width = max(x + 12, 180)
    safe_code = escape(code)
    safe_label = escape(label[:32])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{svg_width}" height="86" '
        f'viewBox="0 0 {svg_width} 86">'
        f'<rect width="100%" height="100%" fill="#ffffff" />'
        f"{''.join(bars)}"
        f'<text x="{svg_width // 2}" y="72" text-anchor="middle" '
        f'font-family="monospace" font-size="11" fill="#0f172a">{safe_code}</text>'
        f'<text x="{svg_width // 2}" y="83" text-anchor="middle" '
        f'font-family="sans-serif" font-size="8" fill="#475569">{safe_label}</text>'
        f"</svg>"
    )

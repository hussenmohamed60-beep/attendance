"""
barcode_utils.py — generate a scannable code per section and decode photos of it.

Uses QR codes rather than a linear (1D) barcode like Code128:
  - they hold data reliably at odd angles / partial lighting from a phone photo
  - they can be decoded with OpenCV alone (cv2.QRCodeDetector), no system-level
    dependency like the zbar library that 1D-barcode decoding usually needs

The QR encodes an actual URL (the app's own address + ?section=CODE), not a
plain text string. That matters: a phone's built-in camera app only offers to
*open* a QR code if it's a real http(s) URL — plain text just shows as text.
Encoding a URL means students can scan with their normal camera app and get
dropped straight onto the Check-In page with the section pre-filled.

If you specifically need a traditional linear barcode (e.g. to match existing
scanner hardware that only reads 1D formats), swap generate_qr_image_bytes()
for the `python-barcode` package instead — ask and this can be adapted.
"""

import re
from io import BytesIO
from typing import Optional, Union
from urllib.parse import parse_qs, urlencode, urlparse

import cv2
import numpy as np
import qrcode
from PIL import Image


def make_section_payload(base_url: str, code: str) -> str:
    """Build the URL that gets encoded into the QR code for a section."""
    query = urlencode({"section": code})
    base = base_url.rstrip("/")
    return f"{base}/?{query}"


def parse_section_payload(payload: Optional[str]) -> Optional[str]:
    """Pull the section code back out of a scanned URL (or plain code, as a
    fallback for anything typed in manually)."""
    if not payload:
        return None
    try:
        parsed = urlparse(payload)
        if parsed.query:
            values = parse_qs(parsed.query).get("section")
            if values:
                return values[0]
    except Exception:
        pass
    return None


def generate_qr_image_bytes(data: str) -> bytes:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def decode_qr_from_uploaded_image(uploaded_file: Union[str, BytesIO]) -> Optional[str]:
    """Decode a QR code from an image. Accepts a filepath or a file-like object
    (e.g. what st.camera_input / st.file_uploader hand back)."""
    image = Image.open(uploaded_file).convert("RGB")
    img_array = np.array(image)
    img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()
    data, points, _ = detector.detectAndDecode(img_bgr)
    return data if data else None


def slugify_code(name: str) -> str:
    """Turn a section name into a short, URL/QR-safe code, e.g.
    'CCNA - Session 2' -> 'CCNA-SESSION-2'."""
    code = re.sub(r"[^A-Za-z0-9]+", "-", name.strip()).strip("-").upper()
    return code or "SECTION"

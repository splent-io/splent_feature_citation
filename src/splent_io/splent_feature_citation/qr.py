"""The QR code of a published dataset, made once per dataset and format
(CT-3, CT-4).

It carries what the dataset is cited as, its DOI's doi.org address, which
resolves wherever the hub moves; a dataset whose identifier is no DOI
carries its landing. dataset drew it again on every request, a PNG with a
logo pasted in, the costliest page a visitor could ask for over and over.

Here the image is cached by what it shows: the address, the format and the
logo (its path and when it last changed), in splent_feature_redis's cache
(REDIS_CACHE_URL) when the product has it, else in the process. The ETag is
that same key, so a browser that has the image gets a 304 without the image
being looked up, and Cache-Control lets it keep it for
CITATION_QR_CACHE_SECONDS. Drawing one is what the hub's limit counts
(throttle.py): an address past it gets a 429, and what the cache holds is
answered whatever its count.
"""

from __future__ import annotations

import hashlib
import logging
import os
from collections import OrderedDict
from io import BytesIO

from flask import current_app, make_response, request
from werkzeug.security import safe_join

from splent_framework.params import param

from splent_io.splent_feature_citation import throttle

logger = logging.getLogger(__name__)

FORMATS = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml"}
#: The version of how the image is drawn; raising it redraws every one.
DRAWING = "1"
LOCAL_ENTRIES = 256

_local: OrderedDict[str, bytes] = OrderedDict()
_redis_clients: dict = {}


def logo_path() -> str | None:
    """The image CITATION_QR_LOGO (else dataset's DATASET_QR_LOGO) names in
    the product's static folder, or None when it names none, a missing file
    or a path outside that folder."""
    logo = (
        str(param("citation", "CITATION_QR_LOGO") or "").strip()
        or str(current_app.config.get("DATASET_QR_LOGO") or "").strip()
    )
    if not logo:
        return None
    static_folder = current_app.static_folder or os.path.join(
        current_app.root_path, "static"
    )
    path = safe_join(static_folder, logo)
    if path is None or not os.path.isfile(path):
        logger.warning("The QR logo names no file in the static folder: %s", logo)
        return None
    return path


def cache_key(target: str, fmt: str, logo: str | None) -> str:
    stamp = f"{logo}:{os.path.getmtime(logo)}" if logo else ""
    raw = f"{DRAWING}|{fmt}|{target}|{stamp}"
    return hashlib.sha256(raw.encode()).hexdigest()


def draw(target: str, fmt: str, logo: str | None) -> bytes:
    """The QR code of ``target``: an SVG of paths, or a high resolution PNG
    or JPEG with rounded modules and the logo in the middle."""
    import qrcode

    if fmt == "svg":
        import qrcode.image.svg as qr_svg

        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=4,
            image_factory=qr_svg.SvgPathImage,
        )
        qr.add_data(target)
        qr.make(fit=True)
        out = BytesIO()
        qr.make_image().save(out)
        return out.getvalue()

    from PIL import Image, ImageDraw
    from qrcode.image.styledpil import StyledPilImage
    from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=24, border=4
    )
    qr.add_data(target)
    qr.make(fit=True)
    img = qr.make_image(
        image_factory=StyledPilImage,
        module_drawer=RoundedModuleDrawer(radius_ratio=0.9),
        fill_color="black",
        back_color="white",
    ).convert("RGBA")

    if logo:
        mark = Image.open(logo).convert("RGBA")
        width, height = img.size
        size = max(80, width // 5)
        mark.thumbnail((size, size), Image.Resampling.LANCZOS)
        padding = max(8, size // 12)
        backing = Image.new(
            "RGBA", (mark.width + 2 * padding, mark.height + 2 * padding), (0, 0, 0, 0)
        )
        ImageDraw.Draw(backing).rounded_rectangle(
            [(0, 0), (backing.width - 1, backing.height - 1)],
            radius=max(10, backing.width // 5),
            fill=(255, 255, 255, 255),
        )
        img.paste(
            backing,
            ((width - backing.width) // 2, (height - backing.height) // 2),
            backing,
        )
        img.paste(mark, ((width - mark.width) // 2, (height - mark.height) // 2), mark)

    out = BytesIO()
    if fmt == "jpg":
        flat = Image.new("RGB", img.size, (255, 255, 255))
        flat.paste(img, mask=img.split()[3])
        flat.save(out, format="JPEG", quality=95, optimize=True)
    else:
        img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _redis():
    config = current_app.config
    url = config.get("REDIS_CACHE_URL")
    if config.get("TESTING") or not url:
        return None
    client = _redis_clients.get(url)
    if client is None:
        try:
            import redis

            client = _redis_clients[url] = redis.Redis.from_url(url)
        except Exception:
            logger.exception("QR cache unavailable")
            return None
    return client


def image(target: str, fmt: str, logo: str | None, key: str) -> bytes:
    """The image of ``key``, drawn only when no cache holds it."""
    cached = _local.get(key)
    if cached is not None:
        _local.move_to_end(key)
        return cached
    client = _redis()
    redis_key = f"citation:qr:{key}"
    if client is not None:
        try:
            cached = client.get(redis_key)
        except Exception:
            logger.exception("QR cache read failed")
    if cached is None:
        throttle.spend()
        cached = draw(target, fmt, logo)
        if client is not None:
            try:
                client.set(
                    redis_key, cached, ex=param("citation", "CITATION_QR_CACHE_SECONDS")
                )
            except Exception:
                logger.exception("QR cache write failed")
    _local[key] = cached
    while len(_local) > LOCAL_ENTRIES:
        _local.popitem(last=False)
    return cached


def response(target: str, fmt: str, download: bool, filename: str):
    """The QR of ``target`` as a response, a 304 for a browser that has it."""
    fmt = {"jpeg": "jpg"}.get(fmt, fmt)
    fmt = fmt if fmt in FORMATS else "png"
    logo = None if fmt == "svg" else logo_path()
    key = cache_key(target, fmt, logo)
    max_age = int(param("citation", "CITATION_QR_CACHE_SECONDS"))
    if request.if_none_match.contains(key):
        resp = make_response("", 304)
    else:
        try:
            body = image(target, fmt, logo, key)
        except throttle.TooMany as error:
            return throttle.refused(error)
        resp = make_response(body)
        resp.headers["Content-Type"] = FORMATS[fmt]
        disposition = "attachment" if download else "inline"
        resp.headers["Content-Disposition"] = (
            f'{disposition}; filename="{filename}.{fmt}"'
        )
    resp.set_etag(key)
    resp.headers["Cache-Control"] = f"public, max-age={max_age}"
    return resp

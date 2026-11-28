"""Shared helpers for private, per-run TV captures."""
import asyncio
from datetime import datetime, timezone
import hashlib
import http.client
import io
from pathlib import Path
import ssl
import sys
import tempfile
from urllib.parse import urlsplit

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent / "power-on"))
from tv_tls import pinned_context, tls_context


def new_run(parent):
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
    return Path(tempfile.mkdtemp(prefix=stamp, dir=parent))


def read_pin():
    pin = Path("work/tv-cert.sha256").read_text().strip()
    pinned_context(pin)  # Validate the local fingerprint before opening a connection.
    return pin


def download_jpeg(host, uri, pin):
    url = urlsplit(uri)
    if url.scheme != "https" or not url.path.startswith("/resources/"):
        raise ValueError("Unexpected TV capture URI")
    path = url.path + ("?" + url.query if url.query else "")
    client = http.client.HTTPSConnection(host, 3001, context=tls_context(), timeout=6)
    try:
        client.connect()
        cert = client.sock.getpeercert(binary_form=True)
        if hashlib.sha256(cert).hexdigest() != pin:
            raise ssl.SSLCertVerificationError("Capture certificate mismatch")
        client.request("GET", path)
        response = client.getresponse()
        if response.status != 200:
            raise OSError(f"Screenshot HTTP status {response.status}")
        data = response.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            raise ValueError("Oversized screenshot")
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "JPEG":
                raise ValueError("Expected JPEG screenshot")
            image.load()
        return data
    finally:
        client.close()


async def screenshot(tv, host, pin):
    reply = await tv.take_screenshot()
    return await asyncio.to_thread(download_jpeg, host, reply["imageUri"], pin)

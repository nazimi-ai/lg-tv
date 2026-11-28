"""Pin the SSAP TLS peer during the asyncio handshake, before webOS registration."""
import argparse
import hashlib
import hmac
import re
import socket
import ssl
from pathlib import Path


def tls_context():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    # Consumer TVs use a locally enrolled certificate in place of a public CA.
    context.verify_mode = ssl.CERT_NONE
    return context


def pinned_context(fingerprint):
    if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError("Invalid TV certificate fingerprint")

    class PinnedPeer(ssl.SSLObject):
        def do_handshake(self):
            super().do_handshake()
            digest = hashlib.sha256(self.getpeercert(binary_form=True)).hexdigest()
            if not hmac.compare_digest(digest, fingerprint):
                raise ssl.SSLCertVerificationError("TV certificate pin mismatch")

    context = tls_context()
    context.sslobject_class = PinnedPeer
    return context


def enroll(host, path):
    # Trust on first use from the TV's physically confirmed address.
    # This connection never sends an HTTP request, registration, or pairing key.
    with socket.create_connection((host, 3001), timeout=5) as sock:
        with tls_context().wrap_socket(sock, server_hostname=host) as tls:
            digest = hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()
    if path.exists():
        if path.read_text().strip() != digest:
            raise ValueError("Existing pin differs. Verify the TV before re-enrolling.")
    else:
        with path.open("x") as output:
            output.write(digest + "\n")
    print("Enrolled TV certificate SHA-256:", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Address confirmed on the TV on a trusted LAN")
    parser.add_argument("path", type=Path, help="Private local pin file")
    args = parser.parse_args()
    enroll(args.host, args.path)


import ipaddress
import logging
import socket
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class URLVideoDownloader:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.max_size = settings.max_upload_size_mb * 1024 * 1024
        self.timeout = httpx.Timeout(30.0, connect=10.0)

    def _validate_url(self, url: str) -> str:
        """Validate URL and reject private or internal destinations."""

        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname

            if parsed.scheme not in ("http", "https"):
                raise ValueError("Only HTTP and HTTPS URLs are supported.")

            if not hostname:
                raise ValueError("Invalid video URL.")

            if parsed.username or parsed.password:
                raise ValueError("URLs containing credentials are not allowed.")

            if parsed.port and parsed.port not in (80, 443):
                raise ValueError("Only standard HTTP/HTTPS ports are allowed.")

            hostname = hostname.rstrip(".").lower()

            if (
                hostname == "localhost"
                or hostname.endswith(".localhost")
                or hostname.endswith(".local")
            ):
                raise ValueError("Local network URLs are not allowed.")

            # Check literal IP addresses.
            try:
                ip = ipaddress.ip_address(hostname)

                if not ip.is_global:
                    raise ValueError("Private or reserved IP addresses are blocked.")

                return hostname

            except ValueError as exc:
                if "blocked" in str(exc):
                    raise

            # Resolve hostname and reject non-public addresses.
            addresses = socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )

            if not addresses:
                raise ValueError("Could not resolve the video URL.")

            for address in addresses:
                ip = ipaddress.ip_address(address[4][0])

                if not ip.is_global:
                    raise ValueError(
                        "Video URL resolves to a private or reserved address."
                    )

            return hostname

        except (ValueError, socket.gaierror) as exc:
            raise ValueError(f"Invalid or unsafe video URL: {exc}") from exc

    def download(self, url: str) -> Path:
        """Download and validate a direct MP4 video URL."""

        self._validate_url(url)

        temp_path = None

        try:
            with httpx.Client(
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            ) as client:

                with client.stream("GET", url) as response:

                    if response.status_code != 200:
                        raise ValueError(
                            f"Video server returned HTTP {response.status_code}."
                        )

                    content_type = response.headers.get(
                        "content-type", ""
                    ).split(";")[0].strip().lower()

                    if content_type not in (
                        "video/mp4",
                        "application/octet-stream",
                    ):
                        raise ValueError(
                            "The URL must point directly to an MP4 video."
                        )

                    content_length = response.headers.get("content-length")

                    if content_length:
                        if int(content_length) > self.max_size:
                            raise ValueError(
                                "Video exceeds the maximum allowed size."
                            )

                    with tempfile.NamedTemporaryFile(
                        suffix=".mp4",
                        delete=False,
                    ) as temp_file:

                        temp_path = Path(temp_file.name)
                        total_bytes = 0
                        first_chunk = b""

                        for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                            if not chunk:
                                continue

                            total_bytes += len(chunk)

                            if total_bytes > self.max_size:
                                raise ValueError(
                                    "Video exceeds the maximum allowed size."
                                )

                            if len(first_chunk) < 12:
                                first_chunk += chunk[: 12 - len(first_chunk)]

                            temp_file.write(chunk)

                    # MP4 files contain the 'ftyp' signature near the start.
                    if len(first_chunk) < 8 or first_chunk[4:8] != b"ftyp":
                        raise ValueError("Downloaded file is not a valid MP4 video.")

                    if total_bytes == 0:
                        raise ValueError("Downloaded video is empty.")

            logger.info(
                "Video downloaded successfully. Size: %s bytes",
                total_bytes,
            )

            return temp_path

        except Exception:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

            raise

    @staticmethod
    def cleanup(path: Path) -> None:
        """Remove temporary downloaded video."""

        if path and path.exists():
            path.unlink(missing_ok=True)

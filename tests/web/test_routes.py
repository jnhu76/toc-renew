"""Web UI tests."""

from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from epub_toc_fixer.web import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    return TestClient(app)


def _make_epub_bytes() -> bytes:
    """Create a minimal valid EPUB in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
    <rootfiles>
        <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
    </rootfiles>
</container>""",
        )
        zf.writestr(
            "OEBPS/content.opf",
            """<?xml version="1.0"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="uid">
    <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="uid">test-001</dc:identifier>
        <dc:title>Test Book</dc:title>
        <dc:language>en</dc:language>
    </metadata>
    <manifest>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
    <spine>
        <itemref idref="ch1"/>
    </spine>
</package>""",
        )
        zf.writestr(
            "OEBPS/nav.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body>
    <nav epub:type="toc" id="toc">
        <ol><li><a href="ch1.xhtml">Chapter 1</a></li></ol>
    </nav>
</body>
</html>""",
        )
        zf.writestr(
            "OEBPS/ch1.xhtml",
            """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<body>
    <h1>Chapter 1</h1>
    <p>Content.</p>
</body>
</html>""",
        )
    return buf.getvalue()


class TestHealth:
    """Test health endpoint."""

    def test_health(self, client: TestClient):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data


class TestUpload:
    """Test upload and inspect endpoint."""

    def test_upload_epub(self, client: TestClient):
        epub_data = _make_epub_bytes()
        resp = client.post(
            "/api/upload",
            files={"file": ("test.epub", epub_data, "application/epub+zip")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["is_pdf"] is False
        assert "candidates" in data

    def test_upload_rejects_invalid(self, client: TestClient):
        resp = client.post(
            "/api/upload",
            files={"file": ("test.txt", b"not valid", "text/plain")},
        )
        assert resp.status_code == 400


class TestRepair:
    """Test repair endpoint."""

    def test_repair_epub(self, client: TestClient):
        epub_data = _make_epub_bytes()
        resp = client.post(
            "/api/repair",
            files={"file": ("test.epub", epub_data, "application/epub+zip")},
            data={"ai_mode": "off"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "token" in data

    def test_repair_rejects_non_epub(self, client: TestClient):
        resp = client.post(
            "/api/repair",
            files={"file": ("test.txt", b"not an epub", "text/plain")},
        )
        assert resp.status_code == 400

    def test_rejects_invalid_extension(self, client: TestClient):
        resp = client.post(
            "/api/repair",
            files={"file": ("test.docx", b"not a valid file", "application/octet-stream")},
        )
        assert resp.status_code == 400

    def test_download_and_cleanup(self, client: TestClient):
        """Test that download works and token expires."""
        epub_data = _make_epub_bytes()
        resp = client.post(
            "/api/repair",
            files={"file": ("test.epub", epub_data, "application/epub+zip")},
        )
        token = resp.json()["token"]

        # Download
        resp = client.get(f"/api/download/{token}")
        assert resp.status_code == 200
        assert len(resp.content) > 0

        # Token should be expired after download
        resp = client.get(f"/api/download/{token}")
        assert resp.status_code == 404

    def test_expired_token_returns_404(self, client: TestClient):
        resp = client.get("/api/download/nonexistent-token")
        assert resp.status_code == 404


class TestSecurity:
    """Test web security."""

    def test_no_traceback_in_error(self, client: TestClient):
        resp = client.post(
            "/api/repair",
            files={"file": ("test.txt", b"invalid", "text/plain")},
        )
        assert resp.status_code == 400
        # Should not contain Python traceback
        assert "Traceback" not in resp.text
        assert "traceback" not in resp.text.lower()

    def test_no_local_path_in_error(self, client: TestClient):
        resp = client.post(
            "/api/repair",
            files={"file": ("test.txt", b"invalid", "text/plain")},
        )
        # Should not leak server paths
        assert "/home/" not in resp.text
        assert "epub_toc_fixer" not in resp.text

    def test_large_file_rejected(self, client: TestClient):
        """Test that oversized files are rejected."""
        big_data = b"x" * (201 * 1024 * 1024)  # 201 MB
        resp = client.post(
            "/api/repair",
            files={"file": ("big.epub", big_data, "application/epub+zip")},
        )
        # Should get 413 or connection error
        assert resp.status_code in (413, 400, 422)

"""Sidecar HTTP server entry point for Tauri desktop app.

This module provides a standalone HTTP server that can be packaged
as a single-file executable by PyInstaller and bundled as a Tauri sidecar.

The server writes the actual port number to stdout in the format ``PORT:xxxx``
so the Tauri parent process can read it and open the correct URL in the webview.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

import uvicorn
from uvicorn.config import Config
from uvicorn.server import Server


class PortReportingServer(Server):
    """Extends uvicorn Server to write the bound port to stdout after startup."""

    def __init__(self, config: Config) -> None:
        super().__init__(config)
        self._port_written = False

    async def startup(self, sockets: list | None = None) -> None:
        await super().startup(sockets)
        if self.servers and not self._port_written:
            for server in self.servers:
                for sock in server.sockets:
                    port = sock.getsockname()[1]
                    sys.stdout.write(f"PORT:{port}\n")
                    sys.stdout.flush()
                    self._port_written = True
                    return


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
) -> PortReportingServer:
    """Create the uvicorn server instance."""
    from epub_toc_fixer.web import create_app

    app = create_app()
    config = Config(
        app=app,
        host=host,
        port=port,
        log_level="info",
        # Disable uvicorn's default signal handlers; Tauri manages process lifecycle.
        reload=False,
    )
    return PortReportingServer(config)


def main() -> None:
    """Entry point for the sidecar executable."""
    parser = argparse.ArgumentParser(description="EPUB TOC Fixer sidecar server")
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind to (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="Port to bind to (0 = auto-select, default: 0)",
    )
    args = parser.parse_args()

    server = create_server(host=args.host, port=args.port)
    server.run()


if __name__ == "__main__":
    main()

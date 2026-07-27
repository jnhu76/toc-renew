#!/usr/bin/env bash
# Build the Python sidecar executable using PyInstaller.
#
# Usage:
#   ./scripts/build-sidecar.sh              # Build for current platform
#   ./scripts/build-sidecar.sh --install    # Install pyinstaller first
#
# Output: src-tauri/binaries/epub-toc-server-<TARGET_TRIPLE>
#
# Prerequisites:
#   - Python 3.12+ with epub-toc-fixer installed (--all-extras)
#   - pyinstaller: pip install pyinstaller
#   - Rust toolchain (for target triple detection)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# ── Parse args ──────────────────────────────────────────────────

INSTALL=false
for arg in "$@"; do
    case "$arg" in
        --install) INSTALL=true ;;
        -h|--help)
            echo "Usage: $0 [--install]"
            echo "  --install  Install pyinstaller before building"
            exit 0
            ;;
    esac
done

# ── Install pyinstaller if requested ────────────────────────────

if "$INSTALL"; then
    echo "[sidecar] Installing pyinstaller..."
    uv pip install pyinstaller
fi

# ── Detect target triple ────────────────────────────────────────

TARGET=$(rustc --print host-tuple 2>/dev/null || echo "")
if [ -z "$TARGET" ]; then
    # Fallback for older Rust
    TARGET=$(rustc -Vv 2>/dev/null | grep host | cut -d' ' -f2 || echo "")
fi

EXT=""
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
    EXT=".exe"
fi

OUTPUT_NAME="epub-toc-server"
if [ -n "$TARGET" ]; then
    OUTPUT_NAME="epub-toc-server-${TARGET}"
fi

echo "[sidecar] Building for target: ${TARGET:-unknown}"

# ── Build frontend first ────────────────────────────────────────

echo "[sidecar] Building frontend..."
cd "$PROJECT_ROOT/frontend"
npm install
npm run build

# ── Run PyInstaller ─────────────────────────────────────────────

cd "$PROJECT_ROOT"

echo "[sidecar] Running PyInstaller..."

# Determine --add-data separator (: on Linux/macOS, ; on Windows)
SEP=":"
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
    SEP=";"
fi

STATIC_SRC="${PROJECT_ROOT}/src/epub_toc_fixer/web/static"

pyinstaller \
    --onefile \
    --name "$OUTPUT_NAME" \
    --console \
    --add-data "${STATIC_SRC}${SEP}static" \
    --hidden-import=uvicorn.logging \
    --hidden-import=uvicorn.loops \
    --hidden-import=uvicorn.loops.auto \
    --hidden-import=uvicorn.protocols \
    --hidden-import=uvicorn.protocols.http \
    --hidden-import=uvicorn.protocols.http.auto \
    --hidden-import=uvicorn.protocols.websockets \
    --hidden-import=uvicorn.protocols.websockets.auto \
    --hidden-import=uvicorn.lifespan \
    --hidden-import=uvicorn.lifespan.on \
    --hidden-import=click \
    --hidden-import=fastapi \
    --hidden-import=starlette \
    --hidden-import=ebooklib \
    --hidden-import=ebooklib.epub \
    --hidden-import=bs4 \
    --collect-all ebooklib \
    --collect-all lxml \
    --collect-all lxml.etree \
    --collect-all lxml.objectify \
    --collect-all rapidfuzz \
    --collect-all pydantic \
    --collect-all pydantic_settings \
    --collect-all platformdirs \
    --collect-all typer \
    --collect-all rich \
    src/epub_toc_fixer/server.py

# ── Copy to src-tauri/binaries/ ─────────────────────────────────

BINARIES_DIR="$PROJECT_ROOT/src-tauri/binaries"
mkdir -p "$BINARIES_DIR"
cp "dist/${OUTPUT_NAME}${EXT}" "$BINARIES_DIR/${OUTPUT_NAME}${EXT}"

echo "[sidecar] Built: ${BINARIES_DIR}/${OUTPUT_NAME}${EXT}"

# ── Cleanup build artifacts ─────────────────────────────────────

rm -rf build/ "${OUTPUT_NAME}.spec"

echo "[sidecar] Done."

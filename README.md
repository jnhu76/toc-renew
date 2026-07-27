# epub-toc-fixer

<div align="center">

📚 **EPUB/PDF Table of Contents Inspection, Repair & AI Optimization Tool**

[![Tests](https://img.shields.io/badge/tests%20passing-336%2F336-brightgreen)]()
[![Coverage](https://img.shields.io/badge/coverage-76.7%25-brightgreen)]()
[![Ruff](https://img.shields.io/badge/ruff-clean-brightgreen)]()
[![Python](https://img.shields.io/badge/python-%3E%3D3.12-blue)]()
[![License](https://img.shields.io/badge/license-MIT-blue)]()

[中文](./README_zh.md) · [English](#english)

</div>

---

> **Status: Alpha** — Core repair loop tested with 336 passing tests. Real-world EPUB compatibility still being validated. See [CHANGELOG.md](./CHANGELOG.md) and [docs/OPERATING-WORKFLOW.md](./docs/OPERATING-WORKFLOW.md) for details.

---

## Overview

epub-toc-fixer inspects, repairs, and optimizes the table of contents in EPUB and PDF e-books using deterministic rules and optional AI assistance. It provides four interfaces sharing the same core engine:

| Interface | Technology | Use Case |
|-----------|------------|----------|
| **CLI** | Python + Typer | Batch processing, scripting |
| **TUI** | Python + Textual | Interactive terminal usage |
| **Web** | FastAPI + React | Browser-based access |
| **Desktop** | Tauri v2 + Python sidecar | Cross-platform desktop app |

### Key Features

- **Inspect**: View EPUB version, spine, existing TOC, and heading candidates
- **Plan**: Analyze TOC issues deterministically without modifying files
- **Fix**: Repair TOC using deterministic rules
- **AI Optimization**: Optional LLM-powered TOC improvement (OpenAI, Ollama, or any OpenAI-compatible API)
- **Validate**: Verify repaired EPUB structure (strict mode rejects broken links)
- **Diff**: Compare original and repaired files
- **Secure**: ZIP preflight checks, XML external entity protection, read-only source files
- **Post-write validation**: Re-opens output, re-extracts TOC, rejects corrupted files
- **ZIP fidelity**: Unmodified entries preserve original compression method

### Current Status (v0.1.0-alpha)

**Verified capabilities:**
- EPUB 2/3 inspection, planning, and repair
- Missing nav/NCX creation with OPF manifest/spine updates
- Rich-text heading extraction (spans, em, nested elements)
- Stable anchor generation for headings lacking IDs
- href relativization relative to nav/NCX location
- Post-write structural validation
- Idempotent repair (second fix produces stable results)
- 336 passing tests, 76.67% coverage

**Known limitations:**
- ZIP `date_time`, `external_attr`, `extra` not preserved
- Non-flat EPUBs with `../` in manifest hrefs may not resolve correctly
- EPUBCheck requires Java (optional)
- See [CHANGELOG.md](./CHANGELOG.md) for full details

---

## Quick Start

### Prerequisites

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) package manager
- (For Tauri desktop) Rust toolchain + Tauri system dependencies

### Installation

```bash
git clone https://github.com/example/epub-toc-fixer
cd epub-toc-fixer

# Install with all features
uv sync --all-extras

# Minimal CLI only
uv sync
```

---

## Usage

### CLI (Command Line Interface)

The CLI is the primary interface, available with the core installation.

```bash
# Inspect an EPUB file
uv run epub-toc inspect book.epub

# Analyze TOC issues
uv run epub-toc plan book.epub

# Fix TOC deterministically
uv run epub-toc fix book.epub -o book.fixed.epub

# Fix with AI optimization
uv run epub-toc fix book.epub -o book.fixed.epub --ai auto

# Validate repaired file
uv run epub-toc validate book.fixed.epub

# Compare original vs repaired
uv run epub-toc diff book.epub book.fixed.epub

# Interactive TUI
uv run epub-toc tui book.epub

# Start web server
uv run epub-toc serve
```

**Exit Codes**: 0=success, 1=general error, 2=bad arguments, 3=invalid EPUB, 4=security rejection, 5=TOC generation failed, 6=write failure, 7=validation failed, 8=AI failure (no fallback), 9=EPUBCheck error

### TUI (Terminal User Interface)

Interactive terminal interface using Textual.

```bash
# Install TUI dependency
uv run epub-toc tui book.epub
```

Keyboard shortcuts:
- `↑/↓` — Navigate entries
- `Enter` — Select/expand
- `q` — Quit
- `s` — Save/export

### Web Interface

Browser-based interface with FastAPI backend and React frontend.

```bash
# Install web dependencies
uv sync --group web

# Start the server
uv run epub-toc serve --host 127.0.0.1 --port 8000
```

Then open http://127.0.0.1:8000

**API Endpoints**:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/config` | GET | Runtime configuration |
| `/api/config` | POST | Save configuration |
| `/api/upload` | POST | Upload file and inspect |
| `/api/repair` | POST | Repair TOC |
| `/api/validate/{token}` | GET | Validate repaired file |
| `/api/download/{token}` | GET | Download repaired file |
| `/api/toc/edit` | POST | Edit TOC manually |

### Desktop App (Tauri)

Cross-platform desktop application using Tauri v2 with a Python sidecar.

**Prerequisites (Linux)**:
```bash
sudo apt install -y libgtk-3-dev libwebkit2gtk-4.1-dev \
    libayatana-appindicator3-dev librsvg2-dev pkg-config
```

**Build the sidecar**:
```bash
./scripts/build-sidecar.sh --install
```

**Development mode**:
```bash
cd src-tauri
cargo tauri dev
```

**Production build**:
```bash
cd src-tauri
cargo tauri build
```

Output formats:
| Platform | Output |
|----------|--------|
| Linux | `.AppImage`, `.deb` |
| macOS | `.dmg` |
| Windows | `.msi` |

---

## Configuration

Configuration uses the following priority (highest to lowest):
1. Environment variables (`EPUB_TOC_*`)
2. User config file (`~/.config/epub-toc-fixer/config.toml` on Linux)
3. Project `.env` file
4. Default values

### AI Configuration

Configure AI providers through the desktop app's Settings panel, or via environment variables:

```bash
# Disable AI (default)
EPUB_TOC_AI_PROVIDER=off

# OpenAI
EPUB_TOC_AI_PROVIDER=openai
EPUB_TOC_AI_MODEL=gpt-4o-mini
EPUB_TOC_AI_API_KEY=sk-...

# OpenAI-compatible (Tongyi/Qwen, DeepSeek, Kimi, etc.)
EPUB_TOC_AI_PROVIDER=openai-compatible
EPUB_TOC_AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EPUB_TOC_AI_MODEL=qwen-plus
EPUB_TOC_AI_API_KEY=sk-...

# Ollama (local)
EPUB_TOC_AI_PROVIDER=ollama
EPUB_TOC_AI_BASE_URL=http://localhost:11434/v1
EPUB_TOC_AI_MODEL=llama3
```

### Common Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `EPUB_TOC_MAX_UPLOAD_MB` | 200 | Maximum upload size (MB) |
| `EPUB_TOC_PROCESS_TIMEOUT_SECONDS` | 180 | Processing timeout |
| `EPUB_TOC_AI_TIMEOUT_SECONDS` | 60 | AI request timeout |
| `EPUB_TOC_AI_TEMPERATURE` | 0.0 | AI sampling temperature |
| `EPUB_TOC_WEB_HOST` | 127.0.0.1 | Web server host |
| `EPUB_TOC_WEB_PORT` | 8000 | Web server port |
| `EPUB_TOC_WEB_CORS_ORIGINS` | http://localhost:5173,... | Allowed CORS origins |

### EPUBCheck

EPUBCheck is **optional**. The built-in pure-Python validator covers most structural checks. For EPUBCheck support:

1. Install Java Runtime Environment (JRE 11+)
2. Install epubcheck CLI or download the jar
3. Set `EPUB_TOC_EPUBCHECK_PATH` or `EPUB_TOC_EPUBCHECK_JAR`

---

## Development

```bash
# Install all development dependencies
uv sync --all-extras

# Run tests
uv run pytest

# Test coverage
uv run pytest --cov=src

# Linting
uv run ruff check .
uv run ruff format --check .
uv run mypy src

# Frontend development
cd frontend && npm install && npm run dev
```

See [docs/OPERATING-WORKFLOW.md](./docs/OPERATING-WORKFLOW.md) for the full operating and iteration workflow.
See [CHANGELOG.md](./CHANGELOG.md) for version history.

### Project Structure

```
epub-toc-fixer/
├── src/epub_toc_fixer/       # Python package
│   ├── cli/                  # CLI interface (Typer)
│   ├── tui/                  # TUI interface (Textual)
│   ├── web/                  # Web backend (FastAPI)
│   │   └── static/           # Built frontend (production)
│   ├── repair/               # Core repair engine
│   ├── models/               # Domain models
│   ├── inference/            # AI inference logic
│   ├── adapters/             # External tool adapters
│   ├── validation/           # Validation logic
│   └── config.py             # Configuration
├── frontend/                 # React SPA
│   └── src/
├── src-tauri/                # Tauri desktop app (Rust)
│   ├── src/main.rs
│   ├── binaries/             # Python sidecar binary
│   └── tauri.conf.json
├── scripts/
│   └── build-sidecar.sh      # Sidecar build script
├── tests/                    # Test suite
├── docs/                     # Documentation
└── pyproject.toml
```

### Architecture

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   CLI        │  │   TUI        │  │   Web        │  │   Desktop    │
│   (Typer)    │  │   (Textual)  │  │   (FastAPI)  │  │   (Tauri)    │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │                  │
       │  Direct call    │  Direct call     │  HTTP API        │  Sidecar
       ▼                 ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      RepairService (Core Engine)                     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
        ┌──────────┐   ┌────────────┐   ┌───────────┐
        │ EPUB     │   │ AI         │   │ Validator │
        │ Backend  │   │ Reconciler │   │           │
        └──────────┘   └────────────┘   └───────────┘
```

---

## Independent Deployment

Each interface can be deployed independently:

| Mode | Install Command | Available Interfaces |
|------|----------------|---------------------|
| CLI only | `uv sync` | CLI |
| CLI + TUI | `uv sync --group tui` | CLI, TUI |
| CLI + Web | `uv sync --group web` | CLI, Web, SPA |
| Full | `uv sync --all-extras` | All |

See [Deployment Guide](docs/deployment.md) for Docker and CI/CD examples.

---

## Security

- ZIP preflight: path traversal, symlinks, encrypted entries, compression ratio
- XML security: no external entities, no network access, no DTD loading
- Source EPUB is read-only; output writes to new file
- AI receives structured candidates only, never full EPUB content
- Web server binds to `127.0.0.1` by default

---

## License

MIT

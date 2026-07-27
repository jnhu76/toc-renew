# Desktop Development (Tauri)

This document explains how to build and run the epub-toc-fixer desktop application.

## Architecture

The desktop app uses Tauri v2 with a Python sidecar:

- **Tauri (Rust)**: Manages the desktop window and spawns the Python backend
- **Python backend**: The existing FastAPI server, packaged as a standalone executable
- **React frontend**: Served by the FastAPI server as a static SPA

```
┌─────────────────────────────────────────┐
│  Tauri App (Rust)                       │
│  ┌───────────────────────────────────┐  │
│  │  Webview (native WebView)         │  │
│  │  Loads http://127.0.0.1:{port}/   │  │
│  └───────────────────────────────────┘  │
│  │                                     │  │
│  │  sidecar: Python server executable  │  │
│  │  reads PORT:xxxx from stdout        │  │
└─────────────────────────────────────────┘
```

## Prerequisites

### Rust
```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

### Tauri CLI
```bash
cargo install tauri-cli --locked
```

### System Dependencies

**Linux (Ubuntu/Debian)**:
```bash
sudo apt update
sudo apt install -y libgtk-3-dev libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev pkg-config
```

**macOS**: Xcode Command Line Tools (`xcode-select --install`)

**Windows**: Microsoft C++ Build Tools + WebView2 runtime (included in Windows 11)

## Development

### 1. Build the Python sidecar

```bash
./scripts/build-sidecar.sh --install
```

This packages the Python backend as a single-file executable in `src-tauri/binaries/`.

### 2. Run in dev mode

```bash
cd src-tauri
cargo tauri dev
```

This will:
1. Start the Vite dev server (frontend on port 5173)
2. Spawn the Python sidecar
3. Open a desktop window loading the frontend

### 3. Build for production

```bash
# First, build the sidecar
./scripts/build-sidecar.sh

# Then build the Tauri app
cd src-tauri
cargo tauri build
```

The packaged app will be in `src-tauri/target/release/bundle/`.

## Platform-Specific Output

| Platform | Output                          |
|----------|---------------------------------|
| Linux    | `.AppImage`, `.deb`             |
| macOS    | `.dmg`                          |
| Windows  | `.msi`                          |

## Project Structure

```
src-tauri/
├── Cargo.toml              # Rust dependencies
├── tauri.conf.json         # Tauri configuration
├── capabilities/
│   └── default.json        # App permissions
├── icons/                  # App icons
├── binaries/               # Python sidecar (gitignored)
│   └── epub-toc-server-{target-triple}
├── src/
│   └── main.rs             # Rust entry point
└── target/                 # Build output (gitignored)
```

## Adding Native Menu Items

To add a native menu (File, Edit, Help), modify `src/main.rs`:

```rust
.use(tauri::Menu::default)
```

See [Tauri Menu documentation](https://v2.tauri.app/learn/window-menu/) for details.

## Configuration

### AI Configuration

The desktop app configures AI through the **Settings panel** (⚙️ button in the header). Settings are saved to the platform-specific user config file:

| Platform | Config File |
|----------|-------------|
| Linux | `~/.config/epub-toc-fixer/config.toml` |
| macOS | `~/Library/Application Support/epub-toc-fixer/config.toml` |
| Windows | `%LOCALAPPDATA%\epub-toc-fixer\config.toml` |

#### Provider Options

| Provider | Description | Example Base URL |
|----------|-------------|------------------|
| `off` | No AI (deterministic rules only) | — |
| `openai` | OpenAI official API | `https://api.openai.com/v1` |
| `openai-compatible` | OpenAI-compatible APIs (Tongyi/Qwen, DeepSeek, Kimi, etc.) | Varies by provider |
| `ollama` | Local Ollama deployment | `http://localhost:11434/v1` |

#### OpenAI-Compatible API Examples

| Service | Base URL | Model Example |
|---------|----------|---------------|
| 通义千问 (Alibaba) | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| Kimi (Moonshot) | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| 智谱 GLM | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` |
| Ollama (local) | `http://localhost:11434/v1` | `llama3` |

### EPUBCheck

EPUBCheck is **optional**. The built-in pure-Python validator covers most structural checks. EPUBCheck requires Java Runtime (JRE 11+) and the epubcheck tool. If not available, the app works normally with the built-in validator only.

---

## Troubleshooting

### Sidecar fails to start
- Check that the binary exists in `src-tauri/binaries/`
- Check that the binary name matches the target triple
- Run the binary manually to see error output

### WebView shows blank page
- Check the sidecar stdout for the `PORT:` line
- Verify the port is accessible at `http://127.0.0.1:{port}/api/health`

### Build fails on Linux
- Ensure all system dependencies are installed (webkit2gtk, etc.)
- Check that `pkg-config` can find the libraries

### AI connection test fails
- Verify the Base URL ends with `/v1` (e.g., `https://api.openai.com/v1`)
- Check that the API key is valid
- For Ollama, ensure the server is running: `ollama serve`
- Click "测试连接" in the Settings panel to verify
```

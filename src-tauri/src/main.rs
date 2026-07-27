// Prevents additional console window on Windows in release mode
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::sync::Mutex;
use tauri::Emitter;
use tauri::Manager;
use tauri_plugin_shell::process::CommandChild;
use tauri_plugin_shell::process::CommandEvent;
use tauri_plugin_shell::ShellExt;

struct SidecarState {
    child: Mutex<Option<CommandChild>>,
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .manage(SidecarState {
            child: Mutex::new(None),
        })
        .setup(|app| {
            let handle = app.handle().clone();
            let sidecar_command = app
                .shell()
                .sidecar("epub-toc-server")
                .expect("Failed to create sidecar command. Is epub-toc-server bundled?")
                .env("RUST_LOG", "info");

            let (mut rx, child) = sidecar_command
                .spawn()
                .expect("Failed to spawn sidecar");

            // Store child handle for cleanup on exit
            let state = app.state::<SidecarState>();
            *state.child.lock().unwrap() = Some(child);

            // Read the port number from sidecar stdout and open the window
            tauri::async_runtime::spawn(async move {
                while let Some(event) = rx.recv().await {
                    match event {
                        CommandEvent::Stdout(line_bytes) => {
                            let line = String::from_utf8_lossy(&line_bytes);
                            let trimmed = line.trim();
                            if let Some(port_str) = trimmed.strip_prefix("PORT:") {
                                let port = port_str.trim();
                                let url = format!("http://127.0.0.1:{}/", port);
                                match url.parse() {
                                    Ok(parsed_url) => {
                                        eprintln!("[tauri] Parsed URL: {:?}", parsed_url);
                                        if let Some(window) = handle.get_webview_window("main") {
                                            eprintln!("[tauri] Found 'main' window, navigating...");
                                            match window.navigate(parsed_url) {
                                                Ok(_) => {
                                                    eprintln!("[tauri] Window navigated to {}", url);
                                                    // 导航完成后再通知前端
                                                    handle.emit("backend-ready", &url).ok();
                                                    eprintln!("[tauri] Emitted backend-ready event");
                                                }
                                                Err(e) => {
                                                    eprintln!("[tauri] Failed to navigate: {}", e);
                                                }
                                            }
                                        } else {
                                            eprintln!("[tauri] No 'main' window found");
                                            for label in handle.webview_windows().keys() {
                                                eprintln!("[tauri]   window: {}", label);
                                            }
                                        }
                                    }
                                    Err(e) => {
                                        eprintln!("[tauri] Failed to parse URL '{}': {}", url, e);
                                    }
                                }
                            }
                        }
                        CommandEvent::Stderr(line_bytes) => {
                            let line = String::from_utf8_lossy(&line_bytes);
                            eprintln!("[sidecar stderr] {}", line.trim());
                        }
                        CommandEvent::Error(err) => {
                            eprintln!("[sidecar error] {}", err);
                        }
                        CommandEvent::Terminated(payload) => {
                            eprintln!("[sidecar terminated] {:?}", payload);
                            break;
                        }
                        _ => {}
                    }
                }
            });

            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                let state = window.state::<SidecarState>();
                if let Some(child) = state.child.lock().unwrap().take() {
                    let _ = child.kill();
                };
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}

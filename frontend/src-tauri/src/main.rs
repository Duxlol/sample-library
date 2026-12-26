#![windows_subsystem = "windows"]

mod backend;
mod background;
mod hotkey;
mod sleep;
mod small_window;
mod updates;

use std::{
    error::Error, fs, os::windows::process::CommandExt, path::Path, process::Command, sync::Mutex,
};

use backend::Backend;
use tauri::{Manager, State, WebviewUrl, WebviewWindowBuilder, window::Color};

/// `--color-window` in index.css. Without it, the window is white until the page is drawn.
const BACKGROUND: Color = Color(0x21, 0x1c, 0x2b, 0xff);

fn main() {
    tauri::Builder::default()
        // First, so that a second copy ends before it opens the library.
        .plugin(tauri_plugin_single_instance::init(|app, arguments, _| {
            if !arguments
                .iter()
                .any(|argument| argument == background::HIDDEN)
            {
                background::show(app);
            }
        }))
        .plugin(
            tauri_plugin_autostart::Builder::new()
                .arg(background::HIDDEN)
                .build(),
        )
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_drag::init())
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .manage(updates::Found::default())
        .invoke_handler(tauri::generate_handler![
            backend_url,
            show_folder,
            hotkey::hotkey,
            hotkey::set_hotkey,
            small_window::show_small_window,
            background::keeps_running,
            background::set_keep_running,
            background::starts_with_windows,
            background::set_start_with_windows,
            updates::find_update,
            updates::install_update
        ])
        .setup(set_up)
        .run(tauri::generate_context!())
        .expect("the app failed to start");
}

/// Everything the app writes goes into `data` next to the program, so deleting its folder
/// removes all of it.
fn set_up(app: &mut tauri::App) -> Result<(), Box<dyn Error>> {
    let program = std::env::current_exe()?;
    let folder = program.parent().ok_or("the program has no folder")?;
    let data = folder.join("data");
    fs::create_dir_all(&data)?;

    app.manage(Mutex::new(Backend::start(folder, &data)));
    hotkey::set_up(app, &data);
    let hidden = background::set_up(app, &data)?;
    let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::default())
        .title("Klank")
        .inner_size(1000.0, 700.0)
        .background_color(BACKGROUND)
        .visible(!hidden)
        .data_directory(data.join("window"))
        .build()?;
    background::follow(&window);
    if hidden {
        sleep::sleep_soon(&window);
    }
    // After the main window, which the person is waiting for.
    small_window::set_up(app, &data)?;
    Ok(())
}

/// Waits until the backend is ready, so it runs outside the thread that draws the window.
#[tauri::command(async)]
fn backend_url(backend: State<'_, Mutex<Backend>>) -> Result<String, String> {
    let mut backend = backend.lock().map_err(|error| error.to_string())?;
    backend.url()
}

/// Shows a folder in File Explorer, selected, so that it can be dragged from there.
#[tauri::command]
fn show_folder(path: &str) -> Result<(), String> {
    if !Path::new(path).is_dir() {
        return Err("The folder is not there any more.".into());
    }
    Command::new("explorer")
        // Explorer has its own rules for quotes. A folder's name cannot contain one.
        .raw_arg(format!("/select,\"{path}\""))
        .spawn()
        .map_err(|error| error.to_string())?;
    Ok(())
}

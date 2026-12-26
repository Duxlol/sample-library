use std::{
    fs,
    path::{Path, PathBuf},
};

use tauri::{
    App, AppHandle, Emitter, Manager, PhysicalPosition, PhysicalSize, Webview, WebviewUrl,
    WebviewWindow, WebviewWindowBuilder, WindowEvent,
};

use crate::sleep;

const LABEL: &str = "small";

/// Remembers where the user left the window: left, top, width and height in pixels.
struct Place(PathBuf);

/// Makes the window that stays on top of FL Studio. It is hidden until it is needed, because
/// opening a new one takes too long for a hotkey.
pub fn set_up(app: &App, data: &Path) -> tauri::Result<()> {
    let window = WebviewWindowBuilder::new(app, LABEL, WebviewUrl::App("index.html#small".into()))
        .title("Klank")
        .inner_size(400.0, 640.0)
        .min_inner_size(340.0, 480.0)
        .always_on_top(true)
        .maximizable(false)
        .minimizable(false)
        .skip_taskbar(true)
        .visible(false)
        // It opens after the main window, and must not take the keyboard from it.
        .focused(false)
        .data_directory(data.join("window"))
        .build()?;
    let place = data.join("small-window.txt");
    if let Some(saved) = read_place(&place) {
        restore(&window, saved)?;
    }
    app.manage(Place(place));

    sleep::sleep_soon(&window);
    let small = window.clone();
    window.on_window_event(move |event| {
        if let WindowEvent::CloseRequested { api, .. } = event {
            api.prevent_close();
            // Fails only when the app is closing anyway.
            let _ = hide(&small);
        }
    });
    Ok(())
}

pub fn show_or_hide(app: &AppHandle) -> tauri::Result<()> {
    let Some(window) = app.get_webview_window(LABEL) else {
        return Ok(());
    };
    if window.is_visible()? && window.is_focused()? {
        hide(&window)
    } else {
        sleep::wake(&window);
        window.show()?;
        window.set_focus()?;
        // The window and the page in it take the keyboard separately.
        AsRef::<Webview>::as_ref(&window).set_focus()?;
        // The page looks for new sounds, and is ready for typing a search.
        window.emit_to(LABEL, "shown", ())
    }
}

/// For when the hotkey does not work.
#[tauri::command]
pub fn show_small_window(app: AppHandle) -> Result<(), String> {
    show_or_hide(&app).map_err(|error| error.to_string())
}

/// Windows then gives the keyboard back to the program behind it.
fn hide(window: &WebviewWindow) -> tauri::Result<()> {
    save_place(window)?;
    // The page stops its sound.
    window.emit_to(LABEL, "hidden", ())?;
    window.hide()?;
    sleep::sleep_soon(window);
    Ok(())
}

pub fn save_place_before_closing(app: &AppHandle) -> tauri::Result<()> {
    match app.get_webview_window(LABEL) {
        Some(window) => save_place(&window),
        None => Ok(()),
    }
}

fn save_place(window: &WebviewWindow) -> tauri::Result<()> {
    let PhysicalPosition { x, y } = window.outer_position()?;
    let PhysicalSize { width, height } = window.inner_size()?;
    // Without the file, the window opens in the middle again, which is no reason to stop.
    let _ = fs::write(
        &window.state::<Place>().0,
        format!("{x} {y} {width} {height}"),
    );
    Ok(())
}

fn read_place(file: &Path) -> Option<[i32; 4]> {
    let text = fs::read_to_string(file).ok()?;
    let numbers: Vec<i32> = text
        .split(' ')
        .map_while(|part| part.parse().ok())
        .collect();
    numbers.try_into().ok()
}

fn restore(window: &WebviewWindow, [x, y, width, height]: [i32; 4]) -> tauri::Result<()> {
    // The screen it was on may be gone. The title bar must stay within reach of the mouse.
    let title = (x + width / 2, y + 10);
    let is_on_a_screen = window.available_monitors()?.iter().any(|screen| {
        let (left, top) = (screen.position().x, screen.position().y);
        let right = left + screen.size().width.cast_signed();
        let bottom = top + screen.size().height.cast_signed();
        (left..right).contains(&title.0) && (top..bottom).contains(&title.1)
    });
    if !is_on_a_screen {
        return Ok(());
    }
    window.set_position(PhysicalPosition::new(x, y))?;
    window.set_size(PhysicalSize::new(width, height))
}

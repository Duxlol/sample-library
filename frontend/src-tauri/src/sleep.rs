//! Hidden windows give their memory back until they are shown again.

use std::{thread, time::Duration};

use tauri::WebviewWindow;
use webview2_com::{
    Microsoft::Web::WebView2::Win32::{
        COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW, COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL,
        ICoreWebView2_3, ICoreWebView2_19, ICoreWebView2Controller,
    },
    TrySuspendCompletedHandler,
};
use windows_core::Interface;

/// The page first has to stop its sound, or to load when the app starts without a window.
const STAY_AWAKE: Duration = Duration::from_secs(30);

/// Lets a hidden window sleep, unless it is shown again soon.
pub fn sleep_soon(window: &WebviewWindow) {
    let window = window.clone();
    thread::spawn(move || {
        thread::sleep(STAY_AWAKE);
        let hidden = window.clone();
        // An older WebView2 cannot sleep, and then the window only uses more memory.
        let _ = window.with_webview(move |webview| {
            // Asked here, because windows are only shown and hidden on this thread.
            if hidden.is_visible().is_ok_and(|visible| !visible) {
                let _ = sleep(&webview.controller());
            }
        });
    });
}

/// Has to come before the window is shown.
pub fn wake(window: &WebviewWindow) {
    // Showing the window wakes the page too, so a failure here is not a problem.
    let _ = window.with_webview(|webview| {
        let _ = wake_up(&webview.controller());
    });
}

fn sleep(controller: &ICoreWebView2Controller) -> windows_core::Result<()> {
    // SAFETY: these are calls to a living webview, on the thread that it belongs to.
    unsafe {
        // Only a page that is not visible can sleep.
        controller.SetIsVisible(false)?;
        let webview = controller.CoreWebView2()?;
        webview
            .cast::<ICoreWebView2_19>()?
            .SetMemoryUsageTargetLevel(COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW)?;
        webview
            .cast::<ICoreWebView2_3>()?
            .TrySuspend(&TrySuspendCompletedHandler::create(Box::new(|_, _| Ok(()))))
    }
}

fn wake_up(controller: &ICoreWebView2Controller) -> windows_core::Result<()> {
    // SAFETY: as above.
    unsafe {
        // This also ends the sleep.
        controller.SetIsVisible(true)?;
        controller
            .CoreWebView2()?
            .cast::<ICoreWebView2_19>()?
            .SetMemoryUsageTargetLevel(COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_NORMAL)
    }
}

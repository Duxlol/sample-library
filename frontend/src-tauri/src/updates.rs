use std::sync::Mutex;

use serde::Serialize;
use tauri::{AppHandle, State, ipc::Channel};
use tauri_plugin_updater::{Error, Update, UpdaterExt};

use crate::{background, small_window};

/// The update that was found, kept here so that the page cannot choose what is installed.
#[derive(Default)]
pub struct Found(Mutex<Option<Update>>);

#[derive(Serialize)]
pub struct Offer {
    version: String,
    /// What changed, from CHANGELOG.md.
    notes: Option<String>,
    /// The update changes how sounds are tagged, so all of them are tagged again.
    tags_again: bool,
}

/// Asks the releases page for a newer version.
#[tauri::command]
pub async fn find_update(app: AppHandle, found: State<'_, Found>) -> Result<Option<Offer>, String> {
    let program = std::env::current_exe().map_err(|error| error.to_string())?;
    let folder = program.parent().ok_or("the program has no folder")?;
    // Windows only remembers the folder of the last installation, which can be another copy of
    // the app. The installer wants its folder last and without quotes, even when it has spaces.
    let update = app
        .updater_builder()
        .installer_arg(format!("/D={}", folder.display()))
        .build()
        .map_err(describe)?
        .check()
        .await
        .map_err(describe)?;
    let offer = update.as_ref().map(|update| Offer {
        version: update.version.clone(),
        notes: update.body.clone(),
        tags_again: update.raw_json["analysis_version"] != env!("ANALYSIS_VERSION"),
    });
    *found.0.lock().map_err(|error| error.to_string())? = update;
    Ok(offer)
}

/// Downloads the update, reports the percentage, and hands over to the installer. That closes
/// the app, replaces it and opens it again.
#[tauri::command]
pub async fn install_update(
    app: AppHandle,
    found: State<'_, Found>,
    progress: Channel<u64>,
) -> Result<(), String> {
    let update = found.0.lock().map_err(|error| error.to_string())?.clone();
    let update = update.ok_or("There is no update to install.")?;
    let (mut received, mut reported) = (0, 0);
    let on_chunk = |length: usize, total: Option<u64>| {
        received += length as u64;
        let percent = received * 100 / total.unwrap_or(u64::MAX).max(1);
        if percent > reported {
            reported = percent;
            // Fails only when the window is closing.
            let _ = progress.send(percent);
        }
    };
    let installer = update.download(on_chunk, || ()).await.map_err(describe)?;
    // The window's place is worth less than the update.
    let _ = small_window::save_place_before_closing(&app);
    background::show_after_update(&app);
    update.install(installer).map_err(describe)
}

fn describe(error: Error) -> String {
    match error {
        Error::Reqwest(_) | Error::Network(_) => {
            "The update could not be downloaded. Check your internet connection.".into()
        }
        Error::Minisign(_)
        | Error::Base64(_)
        | Error::SignatureUtf8(_)
        | Error::SignedVersionMismatch { .. }
        | Error::MissingSignedVersion => {
            "This update is damaged or not from the maker of this app, so it was not installed."
                .into()
        }
        other => format!("The update could not be installed: {other}"),
    }
}

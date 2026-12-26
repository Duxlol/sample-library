use std::fs;

/// Where the version of the tagging is, which an update can change.
const ANALYSIS: &str = "../../backend/app/analysis/results.py";

fn main() {
    println!("cargo:rerun-if-changed={ANALYSIS}");
    let source = fs::read_to_string(ANALYSIS).expect("the backend is missing");
    let version = source
        .lines()
        .find_map(|line| line.strip_prefix("ANALYSIS_VERSION = "))
        .expect("the analysis has no version")
        .trim_matches('"');
    println!("cargo:rustc-env=ANALYSIS_VERSION={version}");

    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&[
            "backend_url",
            "show_folder",
            "hotkey",
            "set_hotkey",
            "show_small_window",
            "keeps_running",
            "set_keep_running",
            "starts_with_windows",
            "set_start_with_windows",
            "find_update",
            "install_update",
        ]),
    ))
    .expect("failed to prepare the Tauri build");
}

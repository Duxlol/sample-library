# Klank

A free, open-source desktop sample library for Windows and FL Studio, in the spirit of Splice and FL Cloud. It runs on your own computer, with your own folders and openly licensed sounds.

**Status:** early development. You can import a folder, browse it and listen.

## Planned for the first version

- Import sounds from your folders, and keep the author and license of each one.
- Tag each sound automatically by type, tempo and key.
- Find sounds by filter, keyword or description, and preview them from the keyboard.
- Drag a sound straight into FL Studio.

The [master plan](open_source_sample_library_master_plan.md) has the full design and the order of work. Decisions made along the way are in [docs/decisions.md](docs/decisions.md).

## Try the Windows app

You don't need any developer tools.

Finished versions will be on the [releases page](../../releases). To try the newest build before that, open the latest successful run of [Windows app](../../actions/workflows/windows-app.yml) while signed in to GitHub, and download one of these:

- **`klank-installer`** has `Klank Setup.exe`. It adds the app to the Start menu and needs no administrator. When a newer version is on the releases page, the app shows **Update available**, and one click installs it. To update by hand, run a newer installer.
- **`klank-windows`** is the app without an installer. Unzip it and open `Klank.exe`.

Neither is signed, so Windows may show a warning for an unknown publisher.

While the app is running, Ctrl+Shift+Space opens a small window that stays on top of other programs, and pressing it again hides it. You can choose other keys in the full window's settings. Esc stops the sound that is playing in either window, and hiding the small window stops its sound too.

Closing the full window leaves the app running next to the clock, so that these keys keep working. Click its icon there to open the window again, or right-click it to quit. The settings have a switch to quit on closing instead, and one to start the app with Windows.

The app keeps its database and temporary files in a `data` folder next to the program. It also has a `Test Sounds` folder to try.

### Move from the unzipped app to the installed one

Close the app, run the installer, and choose the folder that has your `Klank.exe` (`Sample Library.exe` in version 0.1.0) and `data`. The app is updated there and your library stays, so nothing is tagged again. To have the app somewhere else, move that whole folder before you run the installer.

### Update from Sample Library 0.1.0

Klank was called Sample Library until version 0.1.0. An update replaces the old program and its shortcuts, and leaves your library where it is. That folder keeps its old name. If you pinned the old app to the taskbar, pin Klank again.

### Remove the app

Uninstall it in Windows' settings. Your library's database stays unless you tick **Delete the application data**. If you only unzipped the app, turn off **Start Klank with Windows** in its settings, quit it, and delete its folder. Your sounds and the folder with your copied collections stay where they are.

### Backups

Tags are saved while the app works, so you can update in the middle of tagging, and it continues afterwards. Before an update changes the database, the app saves a copy of it in the `data` folder as `library.backup.db`. Each new copy replaces the last.

## Run it from source

Install the tools once. On Windows, in PowerShell:

```powershell
winget install --id astral-sh.uv
winget install --id OpenJS.NodeJS.LTS
winget install --id Casey.Just
```

Open a new terminal in the project folder, then:

```shell
just setup
just dev
```

Open http://127.0.0.1:5173. Paste the path of a folder to import it (later ones go in Settings), then browse with Up and Down, and press Space to replay. Click in a waveform to play from there. Ctrl+F goes to the search box, Tab to the filters, and Esc back to the sounds. `just setup` also downloads Python if you don't have the right version.

`just package` builds the Windows app. It also needs [Rust](https://www.rust-lang.org/tools/install).

To prepare a release, raise the version in `frontend/src-tauri/tauri.conf.json`, add its section to [CHANGELOG.md](CHANGELOG.md) from the "Patch note" lines of the merged pull requests, let the [Windows check](.github/workflows/windows-app.yml) update from the version published before it, and get that into `main`. The [Release](../../actions/workflows/release.yml) workflow then starts by itself, and asks for your approval before it uses the signing key. It makes a draft that only you can see. Without a new version number, it does nothing. You can also start it by hand. Nothing is public until you open it on the releases page and press **Publish release**.

The workflow signs the installer with the secrets `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` in the GitHub environment `release`. Limit that environment to `main`, with yourself as required reviewer, and keep the secrets nowhere else on GitHub. Keep a copy of both elsewhere, because GitHub never shows them again. The public key that belongs to it is in `tauri.conf.json`, and the app accepts no other.

Run `just check` before opening a pull request. `just` on its own lists every command.

`just bench` times the API with 80,000 made-up sounds. It works in a temporary folder and does not touch your library.

## Layout

| Folder | Contents |
|---|---|
| `backend/` | Python API, database and audio analysis |
| `frontend/` | React interface, with the Tauri desktop app in `src-tauri/` |
| `tools/` | The check that uses the built Windows app |
| `docs/` | Decisions and sound source terms |

## License

The code is under the [MIT License](LICENSE). It does not cover sounds you import or download, which keep their own licenses.

`Licenses.txt` in the Windows app has the licenses of the free software it contains. The app also contains Microsoft's Visual C++ files, unchanged and under [Microsoft's terms](https://learn.microsoft.com/visualstudio/releases/2026/redistribution).

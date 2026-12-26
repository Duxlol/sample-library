# Prepares the check of updates: an app that thinks it is an old version, and a signed update to
# the version in "dist". Both use a throwaway key and an address on this PC. Run it after
# `just installer`, as it replaces the program in Rust's own folder:
# make_update.ps1 <new folder for the old app> <new folder for the update> <address of the update>
param([string]$OldApp, [string]$Update, [string]$Address)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location "$PSScriptRoot/../../frontend"

$version = (Get-Content -Raw src-tauri/tauri.conf.json | ConvertFrom-Json).version
New-Item -ItemType Directory $Update | Out-Null
Copy-Item '../dist/installer/Klank Setup.exe' "$Update/setup.exe"
$key = "$Update/throwaway.key"
npx tauri signer generate --ci --password check --write-keys $key
npx tauri signer sign --private-key-path $key --password check --app-version $version "$Update/setup.exe"

$analysis = (Select-String '^ANALYSIS_VERSION = "(.*)"' ../backend/app/analysis/results.py).Matches[0].Groups[1].Value
@{
    version = $version
    notes = "`n- A test of the patch notes."
    analysis_version = $analysis
    platforms = @{
        'windows-x86_64' = @{
            url = "$Address/setup.exe"
            signature = [IO.File]::ReadAllText("$Update/setup.exe.sig")
        }
    }
} | ConvertTo-Json -Depth 5 | Set-Content "$Update/latest.json"

# Tauri adds this to the settings in tauri.conf.json.
$env:TAURI_CONFIG = @{
    version = '0.0.1'
    plugins = @{
        updater = @{
            endpoints = @("$Address/latest.json")
            pubkey = [IO.File]::ReadAllText("$key.pub")
            dangerousInsecureTransportProtocol = $true
        }
    }
} | ConvertTo-Json -Depth 5 -Compress
cargo build --release --locked --manifest-path src-tauri/Cargo.toml
Copy-Item -Recurse '../dist/Klank' $OldApp
Copy-Item src-tauri/target/release/sample-library.exe "$OldApp/Klank.exe"
Pop-Location

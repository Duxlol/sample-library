use std::{
    fs::File,
    io::{self, BufRead, BufReader},
    path::Path,
    process::{Child, Command, Stdio},
    time::{SystemTime, UNIX_EPOCH},
};

/// The Python program that holds the library. It closes itself when its input closes, which
/// Windows does for us however this app ends, so it never keeps running alone.
pub struct Backend {
    child: io::Result<Child>,
    url: Option<String>,
}

impl Backend {
    pub fn start(folder: &Path, data: &Path) -> Self {
        Self {
            child: spawn(folder, data),
            url: None,
        }
    }

    pub fn url(&mut self) -> Result<String, String> {
        if let Some(url) = &self.url {
            return Ok(url.clone());
        }
        let child = self.child.as_mut().map_err(|error| error.to_string())?;
        let output = child.stdout.as_mut().ok_or("the backend has no output")?;
        let mut port = String::new();
        BufReader::new(output)
            .read_line(&mut port)
            .map_err(|error| error.to_string())?;
        let port: u16 = port
            .trim()
            .parse()
            .map_err(|_| "the backend stopped. See data\\backend.log")?;
        let url = format!("http://127.0.0.1:{port}");
        self.url = Some(url.clone());
        Ok(url)
    }
}

fn spawn(folder: &Path, data: &Path) -> io::Result<Child> {
    let started = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default();
    let mut command = Command::new(folder.join("backend").join("python.exe"));
    command
        .args(["-m", "app.desktop"])
        .env("SAMPLE_LIBRARY_DATA_DIR", data)
        // For the start times in the log.
        .env(
            "SAMPLE_LIBRARY_STARTED_AT",
            started.as_secs_f64().to_string(),
        )
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(File::create(data.join("backend.log"))?);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    command.spawn()
}

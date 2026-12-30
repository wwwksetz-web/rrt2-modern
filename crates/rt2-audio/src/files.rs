//! Locating the original install's audio files. Read-only: nothing is written next to the game.

use std::path::{Path, PathBuf};

/// Archives in the game's precedence order (`docs/formats/pk2.md`, "Precedência": the patch with
/// the alphabetically larger name wins).
pub const ARCHIVES: [&str; 4] = ["RT2_11PL.PK2", "RT2_09GO.PK2", "RT2_06.PK2", "RT2.PK2"];

#[derive(Debug, Clone)]
pub struct GameFiles {
    dir: PathBuf,
}

impl GameFiles {
    pub fn new(dir: impl Into<PathBuf>) -> Self {
        Self { dir: dir.into() }
    }

    /// Install directory from the `RT2_DIR` environment variable.
    pub fn from_env() -> Option<Self> {
        std::env::var_os("RT2_DIR").map(Self::new)
    }

    pub fn dir(&self) -> &Path {
        &self.dir
    }

    /// Raw bytes of the archives that exist, in precedence order (`RT2.PK2` is required).
    pub fn read_archives(&self) -> std::io::Result<Vec<Vec<u8>>> {
        let mut out = Vec::new();
        for name in ARCHIVES {
            match std::fs::read(self.dir.join("data").join(name)) {
                Ok(bytes) => out.push(bytes),
                Err(e) if e.kind() == std::io::ErrorKind::NotFound && name != "RT2.PK2" => {}
                Err(e) => return Err(e),
            }
        }
        Ok(out)
    }

    /// `data2` directory (music).
    pub fn music_dir(&self) -> PathBuf {
        self.dir.join("data2")
    }

    /// File names of the `*.mp3` files in `data2`, unsorted (the playlist sorts them).
    pub fn music_files(&self) -> std::io::Result<Vec<String>> {
        mp3_names(&self.music_dir())
    }

    /// `anim` directory (Smacker videos).
    pub fn anim_dir(&self) -> PathBuf {
        self.dir.join("anim")
    }
}

fn mp3_names(dir: &Path) -> std::io::Result<Vec<String>> {
    let mut out = Vec::new();
    for entry in std::fs::read_dir(dir)? {
        let name = entry?.file_name().to_string_lossy().into_owned();
        if Path::new(&name)
            .extension()
            .is_some_and(|e| e.eq_ignore_ascii_case("mp3"))
        {
            out.push(name);
        }
    }
    Ok(out)
}

/// Full paths of the extra tracks shipped with this program (`music` beside the executable),
/// sorted by name. Empty when the folder is missing.
pub fn extra_music() -> Vec<String> {
    std::env::current_exe()
        .ok()
        .and_then(|exe| Some(tracks_in(&exe.parent()?.join("music"))))
        .unwrap_or_default()
}

fn tracks_in(dir: &Path) -> Vec<String> {
    let mut names = mp3_names(dir).unwrap_or_default();
    names.sort();
    names
        .iter()
        .map(|n| dir.join(n).to_string_lossy().into_owned())
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn missing_dir_is_an_error() {
        assert!(GameFiles::new("/nonexistent/rt2").read_archives().is_err());
        assert!(GameFiles::new("/nonexistent/rt2").music_files().is_err());
    }

    #[test]
    fn extra_tracks_are_full_paths_of_mp3_files_only() {
        let dir = std::env::temp_dir().join(format!("rrt2-extra-music-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        for n in ["b.mp3", "a.MP3", "notes.txt"] {
            std::fs::write(dir.join(n), b"").unwrap();
        }
        let got = tracks_in(&dir);
        std::fs::remove_dir_all(&dir).unwrap();
        let want = ["a.MP3", "b.mp3"].map(|n| dir.join(n).to_string_lossy().into_owned());
        assert_eq!(got, want);
        assert!(tracks_in(&dir).is_empty());
    }
}

//! `PATH` for an application launched from Finder.
//!
//! A macOS app started from Finder, the Dock or Launchpad inherits launchd's
//! `PATH`, which is `/usr/bin:/bin:/usr/sbin:/sbin`. Homebrew (`/usr/local/bin`
//! on Intel), MacTeX (`/Library/TeX/texbin`) and npm globals (`codex`, `claude`,
//! `node`) are all missing from it, so every `which` this application and its
//! agent perform would miss tools the user plainly has installed — the same
//! binary launched from a terminal would find them.
//!
//! The fix is a fixed list of well-known directories, appended when they exist
//! and are not already present. It deliberately does **not** run the user's
//! login shell (`zsh -ilc 'echo $PATH'`): that would execute arbitrary dotfiles
//! at every launch and make the result depend on them. `PATH` carries
//! directories, never credentials, and every child environment allowlist already
//! passes it through, so this widens no secret boundary (Decision 0054).

use std::{
    ffi::{OsStr, OsString},
    path::{Path, PathBuf},
};

/// Appends the well-known tool directories to this process's `PATH`. Must run
/// before anything spawns a child or reads `PATH`. A no-op outside macOS.
pub fn augment_for_gui_launch() {
    #[cfg(target_os = "macos")]
    {
        let home = std::env::var_os("HOME").map(PathBuf::from);
        let existing = std::env::var_os("PATH").unwrap_or_default();
        let candidates = macos_tool_directories(home.as_deref());
        if let Some(joined) = join_missing(&existing, &candidates, Path::is_dir) {
            // Edition 2021: `set_var` is safe to call, and this runs first in
            // `run()`, before any thread exists that could be reading the
            // environment concurrently.
            std::env::set_var("PATH", joined);
        }
    }
}

/// The directories a Finder-launched app is missing, in lookup order: Homebrew
/// on Intel and on Apple Silicon, MacTeX, the user-local and npm-global bin
/// folders, then Homebrew's `sbin`. Home-relative entries are skipped when
/// `HOME` is unknown or relative rather than guessed.
#[cfg_attr(not(any(target_os = "macos", test)), allow(dead_code))]
fn macos_tool_directories(home: Option<&Path>) -> Vec<PathBuf> {
    let mut directories = vec![
        PathBuf::from("/usr/local/bin"),
        PathBuf::from("/opt/homebrew/bin"),
        PathBuf::from("/Library/TeX/texbin"),
    ];
    if let Some(home) = home.filter(|home| home.is_absolute()) {
        directories.push(home.join(".local/bin"));
        directories.push(home.join(".npm-global/bin"));
    }
    directories.push(PathBuf::from("/usr/local/sbin"));
    directories
}

/// `existing` with every candidate that `exists` and is not already listed
/// appended in order, or `None` when nothing would change. Pure, so the
/// join-and-dedupe rule is testable on any platform.
#[cfg_attr(not(any(target_os = "macos", test)), allow(dead_code))]
fn join_missing(
    existing: &OsStr,
    candidates: &[PathBuf],
    exists: impl Fn(&Path) -> bool,
) -> Option<OsString> {
    let mut entries: Vec<PathBuf> = std::env::split_paths(existing)
        .filter(|entry| !entry.as_os_str().is_empty())
        .collect();
    let mut changed = false;
    for candidate in candidates {
        if entries.iter().any(|entry| same_entry(entry, candidate)) || !exists(candidate) {
            continue;
        }
        entries.push(candidate.clone());
        changed = true;
    }
    if !changed {
        return None;
    }
    std::env::join_paths(entries).ok()
}

/// `/usr/local/bin` and `/usr/local/bin/` are the same `PATH` entry.
fn same_entry(left: &Path, right: &Path) -> bool {
    left.components().eq(right.components())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn joined(entries: &[&str]) -> OsString {
        std::env::join_paths(entries.iter().map(PathBuf::from)).unwrap()
    }

    fn split(value: &OsStr) -> Vec<PathBuf> {
        std::env::split_paths(value).collect()
    }

    #[test]
    fn missing_directories_are_appended_after_the_existing_path_in_order() {
        let existing = joined(&["/usr/bin", "/bin"]);
        let candidates = [
            PathBuf::from("/usr/local/bin"),
            PathBuf::from("/Library/TeX/texbin"),
        ];
        let result = join_missing(&existing, &candidates, |_| true).unwrap();
        assert_eq!(
            split(&result),
            ["/usr/bin", "/bin", "/usr/local/bin", "/Library/TeX/texbin"]
                .map(PathBuf::from)
                .to_vec()
        );
    }

    #[test]
    fn a_directory_already_on_path_is_not_added_twice() {
        let existing = joined(&["/usr/local/bin/", "/usr/bin"]);
        let candidates = [
            PathBuf::from("/usr/local/bin"),
            PathBuf::from("/usr/local/bin"),
        ];
        assert_eq!(join_missing(&existing, &candidates, |_| true), None);
    }

    #[test]
    fn a_directory_that_does_not_exist_is_skipped() {
        let existing = joined(&["/usr/bin"]);
        let candidates = [
            PathBuf::from("/opt/homebrew/bin"),
            PathBuf::from("/usr/local/bin"),
        ];
        let result = join_missing(&existing, &candidates, |path| {
            path == Path::new("/usr/local/bin")
        })
        .unwrap();
        assert_eq!(
            split(&result),
            ["/usr/bin", "/usr/local/bin"].map(PathBuf::from).to_vec()
        );
    }

    #[test]
    fn an_empty_path_gains_the_candidates() {
        let result =
            join_missing(OsStr::new(""), &[PathBuf::from("/usr/local/bin")], |_| true).unwrap();
        assert_eq!(split(&result), vec![PathBuf::from("/usr/local/bin")]);
    }

    #[test]
    fn the_fixed_list_covers_homebrew_mactex_and_npm_globals() {
        let home = if cfg!(windows) {
            "C:\\Users\\someone"
        } else {
            "/Users/someone"
        };
        let directories = macos_tool_directories(Some(Path::new(home)));
        for expected in [
            PathBuf::from("/usr/local/bin"),
            PathBuf::from("/opt/homebrew/bin"),
            PathBuf::from("/Library/TeX/texbin"),
            Path::new(home).join(".local/bin"),
            Path::new(home).join(".npm-global/bin"),
            PathBuf::from("/usr/local/sbin"),
        ] {
            assert!(directories.contains(&expected), "{expected:?} is missing");
        }
        // Homebrew's own `bin` is consulted before its `sbin`.
        let position = |path: &str| {
            directories
                .iter()
                .position(|entry| entry == Path::new(path))
        };
        assert!(position("/usr/local/bin") < position("/usr/local/sbin"));
    }

    #[test]
    fn home_relative_entries_are_skipped_without_an_absolute_home() {
        for home in [None, Some(Path::new("relative/home"))] {
            let directories = macos_tool_directories(home);
            assert!(directories
                .iter()
                .all(|entry| !entry.ends_with(".local/bin")));
            assert!(directories
                .iter()
                .all(|entry| !entry.ends_with(".npm-global/bin")));
        }
    }
}

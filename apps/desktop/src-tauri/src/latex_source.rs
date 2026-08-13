use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
};

pub const MAX_LATEX_BYTES: u64 = 2 * 1024 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApprovedLatexSourceRef {
    pub schema_version: u32,
    pub source_id: String,
    pub citation_id: String,
    pub title: String,
    pub checksum: String,
    pub byte_size: u64,
    pub line_count: u64,
    pub stored_relative_path: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LatexAttachmentDiagnostic {
    pub code: String,
    pub message: String,
    pub line: Option<u64>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LatexAttachmentInspection {
    pub valid: bool,
    pub title: String,
    pub checksum: Option<String>,
    pub byte_size: u64,
    pub line_count: u64,
    pub preview: String,
    pub diagnostics: Vec<LatexAttachmentDiagnostic>,
}

pub fn inspect(source_path: &str) -> LatexAttachmentInspection {
    let path = Path::new(source_path);
    let title = path
        .file_name()
        .and_then(|value| value.to_str())
        .unwrap_or("LaTeX source")
        .to_owned();
    let mut result = LatexAttachmentInspection {
        valid: false,
        title,
        checksum: None,
        byte_size: 0,
        line_count: 0,
        preview: String::new(),
        diagnostics: Vec::new(),
    };
    if !path.is_absolute() {
        diagnostic(
            &mut result,
            "LATEX_PATH_INVALID",
            "Select one absolute local .tex file.",
            None,
        );
        return result;
    }
    if path
        .extension()
        .and_then(|value| value.to_str())
        .map(str::to_ascii_lowercase)
        .as_deref()
        != Some("tex")
    {
        diagnostic(
            &mut result,
            "LATEX_EXTENSION_INVALID",
            "Only one .tex attachment is supported in Phase 5A.1.",
            None,
        );
        return result;
    }
    let metadata = match fs::symlink_metadata(path) {
        Ok(value) => value,
        Err(error) => {
            diagnostic(
                &mut result,
                "LATEX_READ_FAILED",
                &format!("Could not inspect the selected file: {error}"),
                None,
            );
            return result;
        }
    };
    if metadata.file_type().is_symlink() {
        diagnostic(
            &mut result,
            "LATEX_SYMLINK_REJECTED",
            "Symbolic-link LaTeX attachments are not accepted.",
            None,
        );
        return result;
    }
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > MAX_LATEX_BYTES {
        diagnostic(
            &mut result,
            "LATEX_SIZE_INVALID",
            "The attachment must be a non-empty .tex file no larger than 2 MiB.",
            None,
        );
        result.byte_size = metadata.len();
        return result;
    }
    result.byte_size = metadata.len();
    let bytes = match fs::read(path) {
        Ok(value) => value,
        Err(error) => {
            diagnostic(
                &mut result,
                "LATEX_READ_FAILED",
                &format!("Could not read the selected file: {error}"),
                None,
            );
            return result;
        }
    };
    result.checksum = Some(hex_sha256(&bytes));
    let text = match std::str::from_utf8(bytes.strip_prefix(&[0xef, 0xbb, 0xbf]).unwrap_or(&bytes))
    {
        Ok(value) => value,
        Err(_) => {
            diagnostic(
                &mut result,
                "LATEX_ENCODING_INVALID",
                "The LaTeX source must be valid UTF-8.",
                None,
            );
            return result;
        }
    };
    if text.contains('\0') {
        diagnostic(
            &mut result,
            "LATEX_CONTENT_INVALID",
            "The LaTeX source contains a NUL byte.",
            None,
        );
    }
    result.line_count = text.lines().count().max(1) as u64;
    for (index, raw_line) in text.lines().enumerate() {
        let line = strip_comment(raw_line).to_ascii_lowercase();
        for command in [
            "\\input",
            "\\include",
            "\\subfile",
            "\\includeonly",
            "\\import",
            "\\subimport",
            "\\bibliography",
            "\\addbibresource",
            "\\write18",
            "\\immediate",
            "\\openin",
            "\\openout",
            "\\read",
            "\\write",
            "\\directlua",
        ] {
            if contains_command(&line, command) {
                diagnostic(
                    &mut result,
                    "LATEX_UNSAFE_COMMAND",
                    &format!("{command} is outside the text-only LaTeX boundary."),
                    Some(index as u64 + 1),
                );
            }
        }
        if line.contains("\\usepackage")
            && ["shellesc", "minted", "pythontex", "luacode"]
                .iter()
                .any(|name| line.contains(name))
        {
            diagnostic(
                &mut result,
                "LATEX_UNSAFE_PACKAGE",
                "Execution-capable LaTeX packages are not permitted.",
                Some(index as u64 + 1),
            );
        }
    }
    result.preview = text.chars().take(600).collect();
    result.valid = result.diagnostics.is_empty();
    result
}

pub fn approve(
    root: &Path,
    source_path: &str,
    expected_checksum: &str,
) -> Result<ApprovedLatexSourceRef, String> {
    let inspection = inspect(source_path);
    if !inspection.valid {
        return Err(inspection
            .diagnostics
            .first()
            .map(|item| item.message.clone())
            .unwrap_or_else(|| "The LaTeX attachment is invalid.".into()));
    }
    let checksum = inspection
        .checksum
        .clone()
        .ok_or("LaTeX checksum is unavailable.")?;
    if checksum != expected_checksum {
        return Err("The LaTeX attachment changed after inspection.".into());
    }
    let prefix = &checksum[..16];
    let relative = format!("planning/approved-sources/{checksum}.tex");
    let destination = root.join(Path::new(&relative));
    let manifest = destination.with_extension("json");
    let reference = ApprovedLatexSourceRef {
        schema_version: 1,
        source_id: format!("source_latex_{prefix}"),
        citation_id: format!("SRC_LATEX_{}", prefix.to_ascii_uppercase()),
        title: inspection.title,
        checksum,
        byte_size: inspection.byte_size,
        line_count: inspection.line_count,
        stored_relative_path: relative.replace('\\', "/"),
    };
    let bytes = fs::read(source_path).map_err(io_error)?;
    fs::create_dir_all(
        destination
            .parent()
            .ok_or("Approved-source path is invalid.")?,
    )
    .map_err(io_error)?;
    if destination.exists() {
        if fs::read(&destination).map_err(io_error)? != bytes {
            return Err("The content-addressed LaTeX source is inconsistent.".into());
        }
    } else {
        let temporary = destination.with_extension(format!("{}.tmp", std::process::id()));
        fs::write(&temporary, &bytes).map_err(io_error)?;
        fs::rename(&temporary, &destination).map_err(io_error)?;
    }
    let serialized = serde_json::to_vec_pretty(&reference).map_err(io_error)?;
    if manifest.exists() {
        if fs::read(&manifest).map_err(io_error)? != serialized {
            return Err("The approved LaTeX manifest is inconsistent.".into());
        }
    } else {
        let temporary = manifest.with_extension(format!("{}.tmp", std::process::id()));
        fs::write(&temporary, &serialized).map_err(io_error)?;
        fs::rename(&temporary, &manifest).map_err(io_error)?;
    }
    Ok(reference)
}

pub fn verify(root: &Path, reference: &ApprovedLatexSourceRef) -> Result<PathBuf, String> {
    if reference.schema_version != 1
        || reference.checksum.len() != 64
        || !reference
            .checksum
            .bytes()
            .all(|value| value.is_ascii_hexdigit() && !value.is_ascii_uppercase())
    {
        return Err("The approved LaTeX source reference is invalid.".into());
    }
    let expected_relative = format!("planning/approved-sources/{}.tex", reference.checksum);
    if reference.stored_relative_path != expected_relative {
        return Err("The approved LaTeX source path is invalid.".into());
    }
    let path = root.join(&reference.stored_relative_path);
    let manifest = path.with_extension("json");
    let persisted: ApprovedLatexSourceRef =
        serde_json::from_slice(&fs::read(manifest).map_err(io_error)?).map_err(io_error)?;
    if &persisted != reference {
        return Err(
            "The approved LaTeX source reference does not match its immutable manifest.".into(),
        );
    }
    let bytes = fs::read(&path).map_err(io_error)?;
    if hex_sha256(&bytes) != reference.checksum || bytes.len() as u64 != reference.byte_size {
        return Err("The approved LaTeX source failed checksum revalidation.".into());
    }
    Ok(path)
}

fn diagnostic(
    result: &mut LatexAttachmentInspection,
    code: &str,
    message: &str,
    line: Option<u64>,
) {
    result.diagnostics.push(LatexAttachmentDiagnostic {
        code: code.into(),
        message: message.into(),
        line,
    });
}

fn strip_comment(line: &str) -> &str {
    let bytes = line.as_bytes();
    for (index, value) in bytes.iter().enumerate() {
        if *value == b'%' && (index == 0 || bytes[index - 1] != b'\\') {
            return &line[..index];
        }
    }
    line
}

fn contains_command(line: &str, command: &str) -> bool {
    line.match_indices(command).any(|(index, _)| {
        line[index + command.len()..]
            .chars()
            .next()
            .is_none_or(|next| !next.is_ascii_alphabetic() && next != '@')
    })
}

fn hex_sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn io_error(error: impl std::fmt::Display) -> String {
    error.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    struct TestRoot(PathBuf);
    impl TestRoot {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!("evs-latex-{}", Uuid::new_v4().simple()));
            fs::create_dir_all(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for TestRoot {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn inspection_and_approval_are_checksum_bound() {
        let root = TestRoot::new();
        let source = root.0.join("lesson.tex");
        fs::write(&source, "\\section{Rates}\nUnicode α and $v=dx/dt$.\n").unwrap();
        let inspected = inspect(source.to_str().unwrap());
        assert!(inspected.valid);
        assert_eq!(inspected.line_count, 2);
        let approved = approve(
            &root.0,
            source.to_str().unwrap(),
            inspected.checksum.as_deref().unwrap(),
        )
        .unwrap();
        assert!(verify(&root.0, &approved).unwrap().is_file());
        fs::write(root.0.join(&approved.stored_relative_path), "changed").unwrap();
        assert!(verify(&root.0, &approved).unwrap_err().contains("checksum"));
    }

    #[test]
    fn inspection_rejects_unsafe_multifile_and_wrong_extension() {
        let root = TestRoot::new();
        let unsafe_source = root.0.join("unsafe.tex");
        fs::write(&unsafe_source, "\\input{other.tex}\n\\write18{whoami}").unwrap();
        let inspected = inspect(unsafe_source.to_str().unwrap());
        assert!(!inspected.valid);
        assert!(inspected
            .diagnostics
            .iter()
            .any(|item| item.code == "LATEX_UNSAFE_COMMAND"));
        let wrong = root.0.join("lesson.txt");
        fs::write(&wrong, "text").unwrap();
        assert_eq!(
            inspect(wrong.to_str().unwrap()).diagnostics[0].code,
            "LATEX_EXTENSION_INVALID"
        );
    }
}

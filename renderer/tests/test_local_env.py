from __future__ import annotations

from pathlib import Path

from renderer_agent.local_env import load_local_env, parse_env_file


def test_parse_env_file_skips_comments_blanks_and_empty_values(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        "# comment\n\nOPENROUTER_API_KEY=or-secret\nFUTURE_KEY=\nexport OTHER_KEY=\"quoted\"\n",
        encoding="utf-8",
    )
    assert parse_env_file(path) == {"OPENROUTER_API_KEY": "or-secret", "OTHER_KEY": "quoted"}


def test_load_local_env_uses_repo_root_file_and_does_not_log_values(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("OPENROUTER_API_KEY=from-root\nNEXT_PROVIDER_KEY=later\n", encoding="utf-8")
    (tmp_path / "renderer").mkdir()
    (tmp_path / "renderer" / ".env").write_text("OPENROUTER_API_KEY=from-renderer\n", encoding="utf-8")
    environ = {"PATH": "bin"}
    load_local_env(tmp_path, environ)
    assert environ == {"PATH": "bin", "OPENROUTER_API_KEY": "from-root", "NEXT_PROVIDER_KEY": "later"}


def test_load_local_env_file_overrides_process_values(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("OPENROUTER_API_KEY=project-local\n", encoding="utf-8")
    environ = {"OPENROUTER_API_KEY": "windows-or-shell"}
    load_local_env(tmp_path, environ)
    assert environ["OPENROUTER_API_KEY"] == "project-local"

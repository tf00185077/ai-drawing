"""The configured launcher must execute directly from a client's working directory."""

import os
from pathlib import Path
import subprocess


def test_mcp_entrypoint_executes_directly_from_another_directory(tmp_path: Path) -> None:
    """Losing the POSIX executable bit must fail before uv can start."""
    root = Path(__file__).resolve().parents[2]
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    if os.name == "nt":
        launcher = root / "scripts" / "run-mcp-server.bat"
        (bin_dir / "uv.cmd").write_text(
            "@echo off\ncd\necho %1\necho %2\n", encoding="utf-8"
        )
    else:
        launcher = root / "scripts" / "run-mcp-server.sh"
        uv = bin_dir / "uv"
        uv.write_text('#!/bin/sh\npwd\nprintf \'%s\\n\' "$@"\n', encoding="utf-8")
        uv.chmod(0o755)

    result = subprocess.run(
        [str(launcher)],
        cwd=tmp_path,
        env={**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]},
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )

    working_dir, *arguments = result.stdout.strip().splitlines()
    assert Path(working_dir).resolve() == (root / "mcp-server").resolve()
    assert arguments == ["run", "ai-drawing-mcp"]

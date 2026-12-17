"""Build code owned by the approved tree with the configured toolchain."""

import contextlib
from functools import partial
import hashlib
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

from release_store import ReleaseError, _is_reparse, _require_directory


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def fingerprint(path):
    """Hash relative paths and bytes. Reject links, device files and additional files."""
    _require_directory(path)
    tree = hashlib.sha256()
    for child in sorted(path.iterdir()):
        info = child.lstat()
        if _is_reparse(info):
            raise ReleaseError("unsafe_bundle_link")
        if stat.S_ISDIR(info.st_mode):
            value = "d" + fingerprint(child)
        elif stat.S_ISREG(info.st_mode):
            value = "f" + digest(child)
        else:
            raise ReleaseError("unsafe_bundle_entry")
        tree.update(child.name.encode() + b"\0" + value.encode())
    return tree.hexdigest()


def _tool(settings, key, *, directory=False):
    value = settings.get(key)
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ReleaseError("release_tool_missing")
    path = Path(value)
    _require_directory(path if directory else path.parent)
    if not directory and (not path.is_file() or _is_reparse(path.lstat())):
        raise ReleaseError("release_tool_missing")
    return path


def _run(argv, cwd, env, failure, *, process_job, version=False):
    # No shell, user profiles, service secrets, unbounded build output or interactive prompts.
    try:
        with contextlib.ExitStack() as lifetime:
            process = lifetime.enter_context(subprocess.Popen(
                argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if version else subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            ))
            try:
                attach = lifetime.enter_context(process_job())
                if attach:
                    attach(process)
                output, _ = process.communicate(timeout=600)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                raise
            if process.returncode:
                raise ReleaseError(failure)
            return output
    except (OSError, subprocess.SubprocessError):
        raise ReleaseError(failure) from None


def _copy_tree(source, target):
    fingerprint(source)
    shutil.copytree(source, target, copy_function=shutil.copyfile)


def build(checkout, destination, settings, commit, *, process_job=contextlib.nullcontext):
    run = partial(_run, process_job=process_job)
    tools = {key: _tool(settings, key) for key in ("python", "node", "npm_cli")}
    if settings.get("uv"):
        tools["uv"] = _tool(settings, "uv")
    wheelhouse = _tool(settings, "wheelhouse", directory=True) if settings.get("wheelhouse") else None
    cache = _tool(settings, "npm_cache", directory=True) if settings.get("npm_cache") else None
    scripts = checkout / "scripts/windows-release"
    result = {"tools": {key: digest(path) for key, path in tools.items()},
              "locks": {}, "protocol": 1}
    # Scripts inside a venv may contain absolute names. Build at the final location,
    # then publish the protected manifest and selector only after verification.
    with tempfile.TemporaryDirectory(dir=destination.parent.parent / "private") as temp:
        env = {k: os.environ[k] for k in ("SystemRoot", "COMSPEC", "WINDIR", "SYSTEMDRIVE") if k in os.environ}
        env.update(TMP=temp, TEMP=temp, HOME=temp, USERPROFILE=temp,
                   UV_NO_CONFIG="1", UV_NO_PYTHON_DOWNLOADS="1", UV_CACHE_DIR=temp,
                   PATH=os.pathsep.join([str(tools["node"].parent), str(Path(env.get("SystemRoot", "")) / "System32")]))
        py = run([tools["python"], "-I", "-B", "-c",
                  "import sys; print(sys.version.split()[0])"], temp, env, "python_unavailable", version=True)
        if wheelhouse:
            env["UV_OFFLINE"] = "1"
        result["python"] = py.decode().strip()
        for role in ("backend", "mcp", "discord-bot"):
            lock = scripts / (role + ".lock")
            result["locks"][role] = digest(lock)
            venv = destination / ("env-" + role)
            python = venv / "Scripts/python.exe"
            if "uv" in tools:
                run([tools["uv"], "venv", "--no-project", "--python", tools["python"], venv],
                     temp, env, "venv_failed")
                install = [tools["uv"], "pip", "install", "--link-mode", "copy", "--python", python]
            else:
                run([tools["python"], "-I", "-B", "-m", "venv", venv], temp, env, "venv_failed")
                install = [python, "-I", "-B", "-m", "pip", "--isolated", "install",
                           "--disable-pip-version-check"]
            if wheelhouse:
                install.extend(["--no-index", "--find-links", wheelhouse])
            run([*install, "--only-binary", ":all:", "--require-hashes", "-r", lock],
                temp, env, "locked_wheels_unavailable")
            imports = {"backend": "fastapi,sqlalchemy,uvicorn", "mcp": "mcp,httpx,PIL",
                       "discord-bot": "discord,aiohttp,httpx"}
            run([python, "-I", "-B", "-c", "import " + imports[role]], temp, env, "runtime_import_failed")
            if role == "backend":
                # On Windows a venv's Scripts/python.exe may run a redirector
                # parent, invalidating the service's listener ownership test.
                result["backend_python"] = str(tools["python"])
                result["backend_site"] = str(venv / "Lib/site-packages")
        for rel in ("mcp-server/mcp_server", "discord-bot/bot", ".agents/skills"):
            _copy_tree(checkout / rel, destination / rel)
        _copy_tree(checkout / "publisher/codex/patreon-publish",
                   destination / ".agents/skills/patreon-publish")
        result["locks"]["mcp_source"] = digest(checkout / "mcp-server/uv.lock")
        frontend = Path(temp) / "frontend"
        _copy_tree(checkout / "frontend", frontend)
        result["locks"]["workbench"] = digest(frontend / "package-lock.json")
        result["node"] = run([tools["node"], "--version"], temp, env, "node_missing", version=True).decode().strip()
        env.update(VITE_RELEASE_ID=commit, NPM_CONFIG_USERCONFIG=os.devnull, NPM_CONFIG_CACHE=str(cache or Path(temp) / "npm-cache"))
        offline = ["--offline"] if cache else []
        run([tools["node"], tools["npm_cli"], "ci", *offline, "--ignore-scripts",
              "--no-audit", "--no-fund"], frontend, env, "locked_frontend_unavailable")
        run([tools["node"], frontend / "node_modules/vite/bin/vite.js", "build"],
             frontend, env, "frontend_build_failed")
        dist = frontend / "dist"
        if not any(commit.encode() in js.read_bytes() for js in dist.glob("assets/*.js")):
            raise ReleaseError("frontend_identity_missing")
        _copy_tree(dist, destination / "dist")
    return result

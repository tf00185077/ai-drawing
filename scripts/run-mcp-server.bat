@echo off
REM Run the Windows stdio server from its package directory.
cd /d "%~dp0..\mcp-server" || exit /b 1
uv run ai-drawing-mcp

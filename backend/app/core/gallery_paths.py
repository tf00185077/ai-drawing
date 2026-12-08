"""Portable syntax for Gallery-relative media locators."""


def portable_gallery_relative_path(path: str) -> str | None:
    """Translate a legacy Windows relative path without re-rooting other paths."""
    relative = path.replace("\\", "/")
    if (
        relative.startswith("~")
        or any(char == ":" or ord(char) < 32 or ord(char) == 127 for char in relative)
        or any(part in {"", ".", ".."} for part in relative.split("/"))
    ):
        return None
    return relative

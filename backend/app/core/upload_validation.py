import io
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

from fastapi import UploadFile

from app import config


class UploadValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_filename(raw_name: str | None) -> tuple[str, str]:
    """Return (safe_name, extension) or raise. Strips any folder part."""
    if not raw_name:
        raise UploadValidationError("Missing filename.")
    name = raw_name.replace("\\", "/").split("/")[-1].strip()
    ext = Path(name).suffix.lower()
    if ext not in config.ALLOWED_UPLOAD_EXTENSIONS:
        raise UploadValidationError("Only .py and .zip files are allowed.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return safe_name, ext


async def read_limited(file: UploadFile) -> bytes:
    """Read the upload, refusing anything above the size limit."""
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise UploadValidationError("File is too large.", status_code=413)
    return data


def save_python_file(data: bytes, safe_name: str, dest: Path) -> list[Path]:
    if not data.strip():
        raise UploadValidationError("File is empty.")
    if b"\x00" in data:
        raise UploadValidationError("File looks binary, not Python source.")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise UploadValidationError("File must be UTF-8 text.")
    target = dest / safe_name
    target.write_bytes(data)
    return [target]


def _check_member_path(name: str) -> None:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or (p.parts and ":" in p.parts[0]):
        raise UploadValidationError(f"Unsafe path in ZIP: {name}")


def safe_extract_zip(data: bytes, dest: Path) -> list[Path]:
    """Extract only .py files, with zip-slip, symlink and zip-bomb protection."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise UploadValidationError("File is not a valid ZIP archive.")

    extracted: list[Path] = []
    total = 0
    with zf:
        infos = zf.infolist()
        if len(infos) > config.MAX_FILES_IN_ZIP:
            raise UploadValidationError("ZIP contains too many files.")
        dest_root = dest.resolve()

        for info in infos:
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if stat.S_ISLNK(info.external_attr >> 16):
                raise UploadValidationError(f"Symlinks are not allowed: {name}")
            _check_member_path(name)
            if PurePosixPath(name).suffix.lower() != ".py":
                continue  # ignore non-Python files

            target = (dest_root / name).resolve()
            if not target.is_relative_to(dest_root):
                raise UploadValidationError(f"Unsafe path in ZIP: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)

            with zf.open(info) as src, open(target, "wb") as out:
                while chunk := src.read(65536):
                    total += len(chunk)
                    if total > config.MAX_UNCOMPRESSED_BYTES:
                        raise UploadValidationError("ZIP expands beyond the allowed size.")
                    out.write(chunk)
            extracted.append(target)

    if not extracted:
        raise UploadValidationError("ZIP contains no .py files.")
    return extracted
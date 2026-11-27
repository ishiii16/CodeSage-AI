import io
import zipfile

from fastapi.testclient import TestClient

from app import config
from app.core.sandbox import run_sandbox
from app.main import app

client = TestClient(app)


def post(name: str, data: bytes):
    return client.post("/api/analyze", files={"file": (name, data)})


def make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in entries.items():
            zf.writestr(name, content)
    return buf.getvalue()


# ---------- single .py uploads ----------
def test_valid_py_accepted():
    r = post("a.py", b"print('hi')\n")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "accepted"
    assert body["files"] == ["a.py"]
    assert len(body["run_id"]) == 32


def test_wrong_extension_rejected():
    assert post("notes.txt", b"hello").status_code == 400
    assert post("evil.exe", b"MZ").status_code == 400


def test_empty_file_rejected():
    assert post("a.py", b"").status_code == 400


def test_binary_file_rejected():
    assert post("a.py", b"\x00\x01\x02").status_code == 400


def test_non_utf8_rejected():
    assert post("a.py", b"\xff\xfe\xfa").status_code == 400


def test_oversized_file_rejected(monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 10)
    assert post("a.py", b"x = 1\n" * 5).status_code == 413


def test_missing_file_field():
    assert client.post("/api/analyze").status_code == 422


def test_filename_path_is_stripped():
    r = post("../../x.py", b"x = 1\n")
    assert r.status_code == 200
    assert r.json()["files"] == ["x.py"]


# ---------- zip uploads ----------
def test_valid_zip_accepted():
    data = make_zip({"pkg/a.py": b"x = 1\n", "pkg/__init__.py": b"", "readme.md": b"hi"})
    r = post("project.zip", data)
    assert r.status_code == 200
    assert sorted(r.json()["files"]) == ["pkg/__init__.py", "pkg/a.py"]


def test_zip_slip_rejected():
    assert post("s.zip", make_zip({"../evil.py": b"x = 1"})).status_code == 400


def test_zip_absolute_path_rejected():
    assert post("s.zip", make_zip({"/etc/evil.py": b"x = 1"})).status_code == 400


def test_zip_symlink_rejected():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo("link.py")
        info.external_attr = 0o120777 << 16
        zf.writestr(info, "/etc/passwd")
    assert post("s.zip", buf.getvalue()).status_code == 400


def test_zip_without_py_rejected():
    assert post("s.zip", make_zip({"readme.md": b"hi"})).status_code == 400


def test_invalid_zip_rejected():
    assert post("s.zip", b"this is not a zip").status_code == 400


def test_zip_bomb_rejected(monkeypatch):
    monkeypatch.setattr(config, "MAX_UNCOMPRESSED_BYTES", 50)
    assert post("s.zip", make_zip({"a.py": b"x = 1\n" * 100})).status_code == 400


def test_too_many_files_rejected(monkeypatch):
    monkeypatch.setattr(config, "MAX_FILES_IN_ZIP", 2)
    data = make_zip({"a.py": b"1", "b.py": b"2", "c.py": b"3"})
    assert post("s.zip", data).status_code == 400


# ---------- sandbox ----------
def test_sandbox_is_deleted():
    with run_sandbox() as path:
        assert path.exists()
        (path / "f.py").write_text("x = 1")
    assert not path.exists()
 
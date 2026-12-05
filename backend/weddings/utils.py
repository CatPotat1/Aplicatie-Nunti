"""Archive handling for bulk photo import.

Photographers hand over a whole shoot at once — a 1400-photo `.zip` or `.tar`
is normal — so entries are read one at a time and streamed straight to
storage rather than being pulled into memory.
"""

import tarfile
import zipfile

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff"}
ARCHIVE_EXTENSIONS = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz", ".tar.xz", ".txz")

ARCHIVE_CONTENT_TYPES = {
    "application/zip",
    "application/x-zip-compressed",
    "application/x-tar",
    "application/gzip",
    "application/x-gzip",
    "application/x-bzip2",
    "application/x-xz",
}


def is_archive_upload(uploaded_file):
    name = (uploaded_file.name or "").lower()
    return name.endswith(ARCHIVE_EXTENSIONS) or uploaded_file.content_type in ARCHIVE_CONTENT_TYPES


# Kept under the old name so existing callers/tests don't break.
is_zip_upload = is_archive_upload


def is_image_filename(filename):
    if not filename or filename.startswith("."):
        return False  # hidden files / __MACOSX junk
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    return ext in IMAGE_EXTENSIONS


def _basename(path):
    return path.replace("\\", "/").rsplit("/", 1)[-1]


class ArchiveEntry:
    """One image inside an archive. `open()` returns a file-like object so the
    caller can stream it into storage without materialising it in memory."""

    __slots__ = ("name", "size", "_opener")

    def __init__(self, name, size, opener):
        self.name = name
        self.size = size
        self._opener = opener

    def open(self):
        return self._opener()


class Archive:
    """Uniform reader over zip and tar archives.

    Use as a context manager; `image_entries()` yields only the real image
    files, skipping directories, empty entries, hidden/`__MACOSX` junk and
    anything that isn't a recognised image extension.
    """

    def __init__(self, path):
        self.path = path
        self._zip = None
        self._tar = None

    def __enter__(self):
        if zipfile.is_zipfile(self.path):
            self._zip = zipfile.ZipFile(self.path)
        else:
            # Handles .tar plus gz/bz2/xz variants transparently.
            self._tar = tarfile.open(self.path, "r:*")
        return self

    def __exit__(self, *exc_info):
        if self._zip is not None:
            self._zip.close()
        if self._tar is not None:
            self._tar.close()
        return False

    def image_entries(self, limit=None):
        entries = self._zip_entries() if self._zip is not None else self._tar_entries()
        if limit is not None:
            entries = entries[:limit]
        return entries

    def _zip_entries(self):
        out = []
        for info in self._zip.infolist():
            if info.is_dir() or info.file_size <= 0:
                continue
            name = _basename(info.filename)
            if not is_image_filename(name):
                continue
            out.append(ArchiveEntry(name, info.file_size, lambda i=info: self._zip.open(i)))
        return out

    def _tar_entries(self):
        out = []
        for member in self._tar.getmembers():
            if not member.isfile() or member.size <= 0:
                continue
            name = _basename(member.name)
            if not is_image_filename(name):
                continue
            out.append(ArchiveEntry(name, member.size, lambda m=member: self._tar.extractfile(m)))
        return out

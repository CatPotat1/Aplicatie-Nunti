IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff"}


def is_zip_upload(uploaded_file):
    name = (uploaded_file.name or "").lower()
    return name.endswith(".zip") or uploaded_file.content_type in (
        "application/zip",
        "application/x-zip-compressed",
    )


def is_image_filename(filename):
    if not filename or filename.startswith("."):
        return False  # hidden files / __MACOSX junk
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    return ext in IMAGE_EXTENSIONS

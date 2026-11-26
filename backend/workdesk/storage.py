from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_FILE = 10 * 1024 * 1024


class Storage:
    def __init__(self, root):
        self.root = Path(root).resolve()

    def path(self, name):
        path = (self.root / name).resolve()
        if not path.is_relative_to(self.root):
            raise HTTPException(404, "Dosya bulunamadı.")
        return path

    def read(self, name):
        return self.path(name).read_bytes()

    def save_receipt(self, content):
        if not content or len(content) > MAX_FILE:
            raise HTTPException(422, "Fiş dosyası 1 bayt–10 MB aralığında olmalı.")
        if content.startswith(b"%PDF-"):
            try:
                reader = PdfReader(BytesIO(content), strict=True)
                if reader.is_encrypted or not reader.pages:
                    raise ValueError()
                page = reader.pages[0]
                _ = page.mediabox
                stream = page.get_contents()
                if stream is not None:
                    stream.get_data()
            except (PyPdfError, ValueError, TypeError, KeyError, OSError):
                raise HTTPException(422, "Okunabilir, şifresiz ve en az bir sayfalı PDF fişi yükleyin.") from None
            mime, suffix = "application/pdf", ".pdf"
        else:
            try:
                with Image.open(BytesIO(content)) as image:
                    if image.format not in {"JPEG", "MPO", "PNG"}:  # MPO: çok kareli kamera JPEG'i
                        raise ValueError()
                    mime, suffix = ("image/jpeg", ".jpg") if image.format != "PNG" else ("image/png", ".png")
                    image.verify()
            except (UnidentifiedImageError, ValueError, OSError, Image.DecompressionBombError):
                raise HTTPException(422, "Geçerli JPEG, PNG veya PDF fişi yükleyin.") from None
        name = f"receipts/{uuid4().hex}{suffix}"
        path = self.path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return {
            "storage_path": name,
            "mime_type": mime,
            "size_bytes": len(content),
            "sha256": sha256(content).hexdigest(),
        }

    def remove(self, name):
        self.path(name).unlink(missing_ok=True)

"""Local resume attachment preparation; never uploads files."""
from pathlib import Path
from hashlib import sha256
from hmac import compare_digest
from zipfile import ZipFile, BadZipFile
import re

def prepare_attachment(path,*,private_root,expected_sha256,allowed_formats,max_bytes):
    root=Path(private_root).resolve(strict=True)
    path=Path(path).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Resume must be a private local file")
    if type(max_bytes) is not int or not 0<max_bytes<=20_000_000:
        raise ValueError("Explicit employer size limit required")
    if not isinstance(allowed_formats,(list,tuple,set)) or not set(allowed_formats)<= {".pdf",".docx"}:
        raise ValueError("Unsupported format policy")
    if not isinstance(expected_sha256,str) or not re.fullmatch("[0-9a-f]{64}",expected_sha256):
        raise ValueError("Verified resume digest required")
    suffix=path.suffix.lower()
    if suffix not in allowed_formats:
        raise ValueError("Employer does not accept this format")
    with path.open("rb") as stream:
        data=stream.read(max_bytes+1)
    if not 0<len(data)<=max_bytes:
        raise ValueError("Resume size outside employer limit")
    digest=sha256(data).hexdigest()
    if not compare_digest(digest,expected_sha256):
        raise ValueError("Resume version changed")
    if suffix==".pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF header")
    if suffix==".docx":
        from io import BytesIO
        try:
            with ZipFile(BytesIO(data)) as archive:
                if not {"[Content_Types].xml","word/document.xml"}<=set(archive.namelist()):
                    raise ValueError("Invalid DOCX structure")
        except BadZipFile as exc:
            raise ValueError("Invalid DOCX archive") from exc
    return {"path":str(path),"sha256":digest,"size_bytes":len(data),
            "format":suffix,"review_required":True,"uploaded":False}

from io import BytesIO

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from docx import Document
from starlette.status import HTTP_400_BAD_REQUEST


async def extract_text_from_upload(upload: UploadFile) -> str:
    """Extract text from supported resume file types."""
    data = await upload.read()
    if not data:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    filename = upload.filename or ""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext == "txt":
        await upload.close()
        return data.decode("utf-8", errors="ignore")

    if ext == "pdf":
        reader = PdfReader(BytesIO(data))
        texts = [page.extract_text() or "" for page in reader.pages]
        await upload.close()
        return "\n".join(texts)

    if ext == "docx":
        document = Document(BytesIO(data))
        paragraphs = [p.text for p in document.paragraphs]
        await upload.close()
        return "\n".join(paragraphs)

    await upload.close()
    raise HTTPException(
        status_code=HTTP_400_BAD_REQUEST,
        detail="Unsupported file type. Please upload a PDF, DOCX, or TXT file.",
    )

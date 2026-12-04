"""File upload and text extraction."""

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import get_settings
from app.parsing.parser import ParseError, parse_file
from app.schemas.common import ApiResponse
from app.schemas.files import ParsedFile

router = APIRouter(prefix="/api/files", tags=["files"])


@router.post("/parse", response_model=ApiResponse[ParsedFile])
def parse(file: UploadFile = File(...)) -> ApiResponse[ParsedFile]:
    """Extract clean text from a PDF, DOCX or TXT upload.

    A plain `def` on purpose: parsing is CPU-bound, so FastAPI runs it in a thread pool.
    """
    limit_mb = get_settings().max_upload_mb
    content = file.file.read(limit_mb * 1024 * 1024 + 1)
    if len(content) > limit_mb * 1024 * 1024:
        raise HTTPException(413, detail=f"The file is larger than {limit_mb} MB. Please upload a smaller file.")

    filename = file.filename or "upload"
    try:
        text = parse_file(filename, content)
    except ParseError as e:
        raise HTTPException(e.status_code, detail=e.message) from e

    return ApiResponse(data=ParsedFile(filename=filename, text=text, char_count=len(text)))

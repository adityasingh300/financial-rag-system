"""Document upload, listing, and deletion routes."""

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.models.database import get_store
from app.models.schemas import DocumentInfo, DocumentUploadResponse
from app.rag.document_processor import DocumentProcessor
from app.rag.vector_store import get_vector_store

_processor = DocumentProcessor()
_SUPPORTED_EXTENSIONS = (".pdf", ".txt", ".md", ".csv")


async def upload_document(request: Request) -> JSONResponse:
    try:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            return JSONResponse({"detail": "Missing 'file' upload field."}, status_code=400)

        filename = getattr(upload, "filename", None) or "uploaded.txt"
        lower_name = filename.lower()
        if not lower_name.endswith(_SUPPORTED_EXTENSIONS):
            return JSONResponse(
                {"detail": "Unsupported file type. Use PDF, TXT, MD, or CSV."},
                status_code=400,
            )

        content: bytes = await upload.read()
        if not content:
            return JSONResponse({"detail": "Uploaded file is empty."}, status_code=400)

        if lower_name.endswith(".pdf"):
            chunks = _processor.process_pdf(content, filename)
            file_type = "pdf"
        else:
            text = content.decode("utf-8", errors="replace")
            file_type = lower_name.rsplit(".", 1)[-1]
            chunks = _processor.process_text(text, source=filename, file_type=file_type)

        vector_store = get_vector_store()
        vector_store.add_documents(chunks)

        preview = chunks[0].page_content[:200] if chunks else ""
        doc = get_store().add_document(
            filename=filename,
            file_type=file_type,
            content_preview=preview,
            num_chunks=len(chunks),
        )

        payload = DocumentUploadResponse(
            id=doc.id,
            filename=doc.filename,
            file_type=doc.file_type,
            num_chunks=doc.num_chunks,
            message=f"Successfully processed {len(chunks)} chunks",
        )
        return JSONResponse(payload.model_dump())
    except Exception as exc:
        return JSONResponse({"detail": str(exc)}, status_code=500)


async def list_documents(request: Request) -> JSONResponse:
    docs = get_store().list_documents()
    serialized = [
        DocumentInfo.model_validate(d).model_dump(mode="json") for d in docs
    ]
    return JSONResponse(serialized)


async def delete_document(request: Request) -> JSONResponse:
    try:
        document_id = int(request.path_params["document_id"])
    except (KeyError, ValueError):
        return JSONResponse({"detail": "Invalid document ID."}, status_code=400)

    deleted = get_store().delete_document(document_id)
    if not deleted:
        return JSONResponse({"detail": "Document not found"}, status_code=404)

    removed_chunks = get_vector_store().delete_by_source(deleted.filename)
    return JSONResponse(
        {
            "message": f"Document {deleted.filename} deleted successfully",
            "removed_chunks": removed_chunks,
        }
    )


routes = [
    Route("/documents/upload", upload_document, methods=["POST"]),
    Route("/documents/list", list_documents, methods=["GET"]),
    Route("/documents/{document_id:int}", delete_document, methods=["DELETE"]),
]

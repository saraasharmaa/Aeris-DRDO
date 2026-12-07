import re
import zipfile
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..config import get_settings

router = APIRouter(tags=["docs"])

DOCS = {
    "readme": ("README", "README.md"),
    "architecture": ("Architecture", "ARCHITECTURE.md"),
    "dataset": ("Dataset documentation", "docs/DATASET.md"),
    "mathematics": ("Mathematical foundations", "docs/MATHEMATICS.md"),
    "methodology-mapping": ("Proposal vs implementation", "docs/PROPOSAL_VS_IMPLEMENTATION.md"),
    "implementation-log": ("Implementation log", "IMPLEMENTATION_LOG.md"),
    "claude": ("CLAUDE.md (project rules)", "CLAUDE.md"),
}
PDF = "AERIS_Complete_Technical_Documentation.pdf"


def _err(*a, **k):
    from .main import ApiError
    return ApiError(*a, **k)


@router.get("/docs")
def list_docs():
    root = get_settings().root
    items = [{"id": k, "title": t, "path": p, "available": (root / p).is_file()} for k, (t, p) in DOCS.items()]
    items.append({"id": "methodology", "title": "Original methodology (docx text)", "path": "docs/Problem_Statement_and_Methodology-2.docx",
                  "available": (root / "docs/Problem_Statement_and_Methodology-2.docx").is_file()})
    return {"items": items, "pdf_available": (root / PDF).is_file(), "pdf_name": PDF}


@router.get("/docs/pdf")
def pdf():
    p = get_settings().root / PDF
    if not p.is_file():
        raise _err(404, "pdf_missing", "The technical PDF has not been generated yet (python scripts/build_pdf.py)")
    return FileResponse(p, media_type="application/pdf", filename=PDF)


@router.get("/docs/{doc_id}")
def get_doc(doc_id: str):
    root = get_settings().root
    if doc_id == "methodology":
        p = root / "docs/Problem_Statement_and_Methodology-2.docx"
        if not p.is_file():
            raise _err(404, "doc_missing", "Methodology docx not found")
        x = zipfile.ZipFile(p).read("word/document.xml").decode()
        x = re.sub(r"</w:p>", "\n\n", x); x = re.sub(r"<[^>]+>", "", x)
        import html
        return {"id": doc_id, "title": "Original methodology", "markdown": html.unescape(x)}
    if doc_id not in DOCS:
        raise _err(404, "doc_unknown", f"Unknown document '{doc_id}'")
    t, rel = DOCS[doc_id]
    p = root / rel
    if not p.is_file():
        raise _err(404, "doc_missing", f"{rel} does not exist")
    return {"id": doc_id, "title": t, "markdown": p.read_text()}

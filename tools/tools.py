"""
tools/tools.py
==============
Single source of truth for ALL tool definitions.

Consolidates calculator, get_stock_price, web_search, and rag_tool from
the original langraph_rag_backend.py.  Agents import from here — no
duplicate tool definitions anywhere.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Annotated, Any, Dict, List, Optional

from tools.web_search import web_search as _web_search
import requests
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.tools import InjectedToolArg, tool
from langchain_huggingface import HuggingFaceEmbeddings
from langgraph.prebuilt import InjectedState

from core.config import settings
from core.verification import sanitize_untrusted_text

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared HuggingFace embeddings (loaded once, reused everywhere)
# ---------------------------------------------------------------------------

_embeddings: HuggingFaceEmbeddings | None = None


def get_embeddings() -> HuggingFaceEmbeddings:
    """Return the singleton HuggingFaceEmbeddings instance."""
    global _embeddings
    if _embeddings is None:
        logger.info("Loading HuggingFace embeddings model: %s", settings.embedding_model)
        _embeddings = HuggingFaceEmbeddings(model_name=settings.embedding_model)
    return _embeddings


# ---------------------------------------------------------------------------
# Per-session, per-thread FAISS retriever & persistent storage
# ---------------------------------------------------------------------------
# Key: "{user_id}:{thread_id}"
# In-memory caches:
#   _RETRIEVERS: composite_key -> retriever
#   _VECTOR_STORES: composite_key -> FAISS vector_store instance
#   _RETRIEVER_META: composite_key -> list of doc metadata
#
# Persistent disk layout:
#   <VECTOR_STORE_DIR>/<user_id>/<thread_id>/
#     ├── index.faiss
#     ├── index.pkl
#     └── metadata.json
#
# Provides complete isolation between users and conversation threads, with
# automatic disk persistence across restarts.
# ---------------------------------------------------------------------------

_RETRIEVERS: Dict[str, Any] = {}             # composite_key -> retriever
_VECTOR_STORES: Dict[str, FAISS] = {}        # composite_key -> FAISS vector_store
_RETRIEVER_META: Dict[str, List[dict]] = {}  # composite_key -> list of doc metadata


def _composite(user_id: str, thread_id: str) -> str:
    return f"{user_id}:{thread_id}"


def _sanitize_path_component(component: str) -> str:
    """Sanitize user_id or thread_id to prevent directory traversal attacks."""
    cleaned = re.sub(r"[^a-zA-Z0-9_\-]", "_", (component or "").strip())
    return cleaned or "default"


def get_vector_store_path(user_id: str, thread_id: str) -> Path:
    """
    Return the isolated filesystem path for a (user_id, thread_id) vector store.
    Guarantees confinement within the configured vector store directory.
    Rejects any path traversal characters explicitly.
    """
    raw_user = (user_id or "").strip()
    raw_thread = (thread_id or "").strip()
    if any(seq in raw_user or seq in raw_thread for seq in ("..", "/", "\\")):
        raise ValueError(
            f"Path traversal detected in identifier: user='{user_id}', thread='{thread_id}'"
        )

    base_dir = Path(settings.vector_store_dir).resolve()
    safe_user = _sanitize_path_component(raw_user)
    safe_thread = _sanitize_path_component(raw_thread)
    target_dir = (base_dir / safe_user / safe_thread).resolve()

    if not target_dir.is_relative_to(base_dir):
        raise ValueError(
            f"Path traversal detected: user='{user_id}', thread='{thread_id}'"
        )
    return target_dir


def save_vector_store(
    vector_store: FAISS,
    user_id: str,
    thread_id: str,
    metadata: List[dict],
) -> None:
    """
    Persist a FAISS vector store and its document metadata to isolated disk storage.
    """
    target_dir = get_vector_store_path(user_id, thread_id)
    target_dir.mkdir(parents=True, exist_ok=True)

    # Save FAISS index and docstore files (index.faiss, index.pkl)
    vector_store.save_local(str(target_dir))

    # Save metadata JSON
    meta_path = target_dir / "metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    logger.info("Persisted FAISS vector store and metadata to %s", target_dir)


def load_vector_store(user_id: str, thread_id: str) -> Optional[FAISS]:
    """
    Restore a persisted FAISS vector store from disk for a specific (user_id, thread_id).
    Returns None if missing, corrupted, or untrusted.
    """
    key = _composite(user_id, thread_id)
    if key in _VECTOR_STORES:
        return _VECTOR_STORES[key]

    try:
        target_dir = get_vector_store_path(user_id, thread_id)
    except ValueError as exc:
        logger.warning("Invalid storage path: %s", exc)
        return None

    index_file = target_dir / "index.faiss"
    pkl_file = target_dir / "index.pkl"

    if not (index_file.exists() and pkl_file.exists()):
        return None
    if index_file.is_symlink() or pkl_file.is_symlink():
        logger.warning("Refusing to load symlinked FAISS index files at %s", target_dir)
        return None
    base_resolved = Path(settings.vector_store_dir).resolve()
    if not (index_file.resolve().is_relative_to(base_resolved) and pkl_file.resolve().is_relative_to(base_resolved)):
        logger.warning("Refusing to load FAISS index outside base directory: %s", target_dir)
        return None

    try:
        embeddings = get_embeddings()
        # allow_dangerous_deserialization=True is strictly confined to local paths
        # validated by get_vector_store_path() within settings.vector_store_dir.
        vector_store = FAISS.load_local(
            str(target_dir),
            embeddings,
            allow_dangerous_deserialization=True,
        )
        _VECTOR_STORES[key] = vector_store
        logger.info("Restored FAISS index from disk for %s at %s", key, target_dir)
        return vector_store
    except Exception as exc:
        logger.error(
            "Failed to load FAISS index from %s (file may be corrupted): %s",
            target_dir, exc,
        )
        return None


def load_metadata_from_disk(user_id: str, thread_id: str) -> List[dict]:
    """Load metadata.json from disk if present."""
    try:
        target_dir = get_vector_store_path(user_id, thread_id)
        meta_file = target_dir / "metadata.json"
        if meta_file.exists():
            with open(meta_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
    except Exception as exc:
        logger.warning("Could not read metadata from disk: %s", exc)
    return []


def delete_vector_store(user_id: str, thread_id: str) -> bool:
    """
    Delete the persisted FAISS index directory for a (user_id, thread_id) pair
    and evict the in-memory caches.

    Returns True if the directory existed and was deleted, False if it did not
    exist (or could not be validated). Never raises — errors are logged.

    Safety
    ------
    - Path is validated through ``get_vector_store_path()`` which rejects ``..``,
      ``/``, and ``\\`` in IDs and verifies the resolved path is inside the
      configured ``vector_store_dir`` base directory.
    - Only the in-process caches and the specific directory on disk are touched.
    """
    key = _composite(user_id, thread_id)

    # Evict from all in-memory caches regardless of disk state
    _RETRIEVERS.pop(key, None)
    _VECTOR_STORES.pop(key, None)
    _RETRIEVER_META.pop(key, None)

    try:
        target_dir = get_vector_store_path(user_id, thread_id)
    except ValueError as exc:
        logger.warning("delete_vector_store: invalid path rejected: %s", exc)
        return False

    if not target_dir.exists():
        logger.info(
            "delete_vector_store: no index at %s (already deleted or never created)",
            target_dir,
        )
        return False

    try:
        import shutil
        shutil.rmtree(target_dir)
        logger.info("Deleted FAISS vector store at %s", target_dir)
        # Remove the parent user directory if it is now empty
        parent = target_dir.parent
        if parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
            logger.info("Removed empty user vector store dir at %s", parent)
        return True
    except Exception as exc:
        logger.error("delete_vector_store failed for %s: %s", key, exc)
        return False


def get_retriever(user_id: str, thread_id: str) -> Optional[Any]:
    """
    Get the FAISS retriever for (user_id, thread_id).
    Checks memory cache first, then loads from disk if previously saved.
    """
    key = _composite(user_id, thread_id)
    if key in _RETRIEVERS:
        return _RETRIEVERS[key]

    # Attempt to restore from disk
    vector_store = load_vector_store(user_id, thread_id)
    if vector_store is not None:
        retriever = vector_store.as_retriever(
            search_type="similarity", search_kwargs={"k": 6}
        )
        _RETRIEVERS[key] = retriever
        if key not in _RETRIEVER_META:
            _RETRIEVER_META[key] = load_metadata_from_disk(user_id, thread_id)
        return retriever

    return None


def get_retriever_meta(user_id: str, thread_id: str) -> List[dict]:
    """
    Get the document metadata list for (user_id, thread_id).
    Checks memory cache first, then loads from disk if previously saved.
    """
    key = _composite(user_id, thread_id)
    if key in _RETRIEVER_META and _RETRIEVER_META[key]:
        return _RETRIEVER_META[key]

    meta = load_metadata_from_disk(user_id, thread_id)
    if meta:
        _RETRIEVER_META[key] = meta
        return meta

    return []


# ---------------------------------------------------------------------------
# Multi-Format Document Extraction Helpers
# Supported formats: PDF, DOCX, TXT, Markdown (.md)
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


def _extract_pdf(file_bytes: bytes, filename: str) -> List[Document]:
    """Extract pages from a PDF file as langchain Document objects."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        try:
            loader = PyPDFLoader(tmp_path)
            raw_docs = loader.load()
        except Exception as load_exc:
            logger.error("PyPDFLoader failed for '%s': %s", filename, load_exc)
            raise ValueError(
                f"Could not read '{filename}'. Ensure it is a valid, non-encrypted PDF."
                f" Error: {load_exc}"
            ) from load_exc

        if not raw_docs:
            raise ValueError(f"'{filename}' appears empty — no pages were extracted.")

        docs = []
        for doc in raw_docs:
            if doc.page_content and doc.page_content.strip():
                doc.metadata["source"] = filename
                doc.metadata["doc_type"] = "pdf"
                docs.append(doc)

        if not docs:
            raise ValueError(
                f"'{filename}' has {len(raw_docs)} page(s) but no extractable text. "
                "This is likely a scanned/image-only PDF. Please use a text-based PDF."
            )

        return docs

    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def _extract_docx(file_bytes: bytes, filename: str) -> List[Document]:
    """Extract text from a Word document (.docx) as langchain Document objects."""
    try:
        # First attempt: if python-docx is available, use it
        import docx
        doc = docx.Document(io.BytesIO(file_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_texts = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                if row_texts:
                    paragraphs.append(" | ".join(row_texts))
        full_text = "\n\n".join(paragraphs).strip()
    except ImportError:
        # Robust fallback using Python's built-in zipfile and ElementTree
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError(
                        f"'{filename}' does not contain 'word/document.xml'. "
                        "It may not be a valid .docx file."
                    )
                xml_content = zf.read("word/document.xml")

            root = ET.fromstring(xml_content)
            ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            p_tag = f"{{{ns}}}p"
            t_tag = f"{{{ns}}}t"
            br_tag = f"{{{ns}}}br"

            paragraphs = []
            for p in root.iter(p_tag):
                parts = []
                for elem in p.iter():
                    if elem.tag == t_tag and elem.text:
                        parts.append(elem.text)
                    elif elem.tag == br_tag:
                        parts.append("\n")
                line = "".join(parts).strip()
                if line:
                    paragraphs.append(line)

            full_text = "\n\n".join(paragraphs).strip()
        except zipfile.BadZipFile as bz_exc:
            raise ValueError(
                f"Could not read '{filename}'. File is not a valid or uncorrupted DOCX archive."
            ) from bz_exc
        except ET.ParseError as pe_exc:
            raise ValueError(
                f"Could not parse XML structure of '{filename}': {pe_exc}"
            ) from pe_exc
    except Exception as exc:
        raise ValueError(f"Could not read Word document '{filename}': {exc}") from exc

    if not full_text:
        raise ValueError(f"'{filename}' appears empty — no text could be extracted.")

    return [
        Document(
            page_content=full_text,
            metadata={"source": filename, "doc_type": "docx", "page": None},
        )
    ]


def _extract_txt(file_bytes: bytes, filename: str) -> List[Document]:
    """Extract text from a plain text (.txt) file."""
    text = None
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            text = file_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        text = file_bytes.decode("utf-8", errors="replace")

    clean_text = text.strip()
    if not clean_text:
        raise ValueError(f"'{filename}' appears empty — no text content found.")

    return [
        Document(
            page_content=clean_text,
            metadata={"source": filename, "doc_type": "txt", "page": None},
        )
    ]


def _extract_md(file_bytes: bytes, filename: str) -> List[Document]:
    """Extract text from a Markdown (.md) file."""
    text = None
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            text = file_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        text = file_bytes.decode("utf-8", errors="replace")

    clean_text = text.strip()
    if not clean_text:
        raise ValueError(f"'{filename}' appears empty — no Markdown content found.")

    return [
        Document(
            page_content=clean_text,
            metadata={"source": filename, "doc_type": "md", "page": None},
        )
    ]


# ---------------------------------------------------------------------------
# Multi-Format Ingestion — categories, limits & extractors
#   Documents:      pdf, docx
#   Images:         jpg, jpeg, png, webp, bmp, gif, tiff  (OCR when available)
#   Spreadsheets:   csv, xlsx
#   Presentations:  pptx
#   Data / code:    txt, md, json, py, ipynb, html, xml, sql, log, yaml, ...
#   Archives:       zip (validated, non-executable members only)
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_IMAGE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_ARCHIVE_MEMBERS = 200
MAX_ARCHIVE_TOTAL_BYTES = 100 * 1024 * 1024  # 100 MB uncompressed

TEXT_EXTS = {
    "txt", "md", "markdown", "json", "py", "ipynb", "html", "htm", "xml",
    "sql", "log", "yaml", "yml", "ini", "cfg", "toml", "js", "ts", "tsx",
    "jsx", "java", "c", "cpp", "h", "hpp", "rs", "go", "rb", "sh", "r",
    "css", "scss", "swift", "kt", "php", "pl", "lua", "vue", "srt", "vtt",
}
DOC_EXTS = {"pdf", "docx"}
IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "bmp", "gif", "tiff", "tif"}
SHEET_EXTS = {"csv", "xlsx"}
PRESENT_EXTS = {"pptx"}
ARCHIVE_EXTS = {"zip"}
SUPPORTED_EXTS = TEXT_EXTS | DOC_EXTS | IMAGE_EXTS | SHEET_EXTS | PRESENT_EXTS | ARCHIVE_EXTS

# Never ingest these (executables / binaries) even inside archives.
BLOCKED_EXTS = {
    "exe", "dll", "so", "dylib", "bat", "cmd", "com", "msi", "scr", "ps1",
    "sh", "bin", "jar", "apk", "app", "deb", "rpm",
}


def _decode_bytes(file_bytes: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            return file_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return file_bytes.decode("utf-8", errors="replace")


def _doc_from_text(text: str, filename: str, doc_type: str) -> List[Document]:
    clean = text.strip()
    if not clean:
        raise ValueError(f"'{filename}' appears empty — no text content found.")
    return [Document(page_content=clean, metadata={"source": filename, "doc_type": doc_type, "page": None})]


def _extract_text_like(file_bytes: bytes, filename: str, doc_type: str = "txt") -> List[Document]:
    return _doc_from_text(_decode_bytes(file_bytes), filename, doc_type)


def _extract_ipynb(file_bytes: bytes, filename: str) -> List[Document]:
    """Parse a Jupyter notebook, concatenating markdown + code cell sources."""
    try:
        nb = json.loads(_decode_bytes(file_bytes))
    except json.JSONDecodeError as exc:
        raise ValueError(f"'{filename}' is not valid notebook JSON: {exc}") from exc
    parts: List[str] = []
    for cell in nb.get("cells", []):
        src = cell.get("source", "")
        if isinstance(src, list):
            src = "".join(src)
        src = src.strip()
        if not src:
            continue
        if cell.get("cell_type") == "markdown":
            parts.append(src)
        else:
            parts.append(f"```\n{src}\n```")
    return _doc_from_text("\n\n".join(parts), filename, "ipynb")


def _extract_csv(file_bytes: bytes, filename: str) -> List[Document]:
    """Summarise a CSV: shape, columns, dtypes and a sample of rows."""
    try:
        import pandas as pd

        df = pd.read_csv(io.BytesIO(file_bytes))
    except ImportError:
        return _extract_text_like(file_bytes, filename, "csv")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not parse CSV '{filename}': {exc}") from exc

    lines = [f"Dataset: {filename}", f"Rows: {len(df)}", f"Columns: {len(df.columns)}"]
    lines.append("Columns: " + ", ".join(str(c) for c in df.columns))
    lines.append("Dtypes: " + ", ".join(f"{c}={t}" for c, t in df.dtypes.astype(str).items()))
    try:
        sample = df.head(20).to_csv(index=False)
        lines.append("Sample rows:\n" + sample)
    except Exception:  # noqa: BLE001
        pass
    return _doc_from_text("\n".join(lines), filename, "csv")


def _extract_xlsx(file_bytes: bytes, filename: str) -> List[Document]:
    """Read every worksheet of an .xlsx workbook into a text sheet summary."""
    try:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    except ImportError:
        raise ValueError(
            f"Excel support requires the 'openpyxl' package. Install it with: pip install openpyxl"
        )
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not read workbook '{filename}': {exc}") from exc

    docs: List[Document] = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        header = [str(c) if c is not None else "" for c in rows[0]]
        body = [header]
        for r in rows[1:21]:
            body.append(["" if c is None else str(c) for c in r])
        text = f"Worksheet: {ws.title}\nRows: {ws.max_row} Cols: {ws.max_column}\n" + "\n".join(
            " | ".join(r) for r in body
        )
        docs.append(Document(page_content=text, metadata={"source": filename, "doc_type": "xlsx", "sheet": ws.title, "page": None}))
    if not docs:
        raise ValueError(f"'{filename}' has no readable worksheets.")
    return docs


def _extract_pptx(file_bytes: bytes, filename: str) -> List[Document]:
    """Extract slide text from a .pptx by reading each slide's XML (no extra deps)."""
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            slide_names = sorted(
                (n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                key=lambda n: int(re.search(r"(\d+)", n).group(1)),
            )
            if not slide_names:
                raise ValueError(f"'{filename}' does not contain any slides.")
            a_ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            docs: List[Document] = []
            for idx, name in enumerate(slide_names, start=1):
                root = ET.fromstring(zf.read(name))
                texts = [t.text for t in root.iter(f"{a_ns}t") if t.text and t.text.strip()]
                if texts:
                    docs.append(
                        Document(
                            page_content=f"Slide {idx}:\n" + "\n".join(texts),
                            metadata={"source": filename, "doc_type": "pptx", "slide": idx, "page": None},
                        )
                    )
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Could not read '{filename}'. It is not a valid .pptx file.") from exc
    if not docs:
        raise ValueError(f"'{filename}' has no extractable slide text.")
    return docs


def _ocr_image(file_bytes: bytes) -> Optional[str]:
    """Best-effort OCR. Returns text, or None when OCR is unavailable."""
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(file_bytes))
        return pytesseract.image_to_string(img)
    except Exception:  # noqa: BLE001 — OCR is optional
        return None


def _vision_describe_image(file_bytes: bytes, mime_type: str = "image/png") -> Optional[str]:
    """
    Best-effort image understanding via a vision-capable Groq model if available
    on the configured API key (or configured via GROQ_VISION_MODEL).
    Returns None if no vision-capable model is available.
    """
    api_key = getattr(settings, "groq_api_key", "")
    if not api_key:
        return None

    candidate_models: List[str] = []
    env_vision = os.getenv("GROQ_VISION_MODEL", "").strip()
    if env_vision:
        candidate_models.append(env_vision)

    try:
        resp = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=5,
        )
        if resp.status_code == 200:
            available = {m.get("id", "") for m in resp.json().get("data", [])}
            for known in (
                "meta-llama/llama-4-scout-17b-16e-instruct",
                "meta-llama/llama-4-maverick-17b-128e-instruct",
                "llama-3.2-90b-vision-preview",
                "llama-3.2-11b-vision-preview",
            ):
                if known in available and known not in candidate_models:
                    candidate_models.append(known)
    except Exception:
        pass

    if not candidate_models:
        return None

    import base64
    b64 = base64.b64encode(file_bytes).decode("ascii")
    data_url = f"data:{mime_type};base64,{b64}"

    for model_id in candidate_models:
        try:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model_id,
                    "temperature": 0.2,
                    "max_tokens": 700,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": (
                                        "Describe this image in detail for a research assistant: "
                                        "identify objects, charts/diagrams, layout, colors, and "
                                        "transcribe any visible text accurately."
                                    ),
                                },
                                {"type": "image_url", "image_url": {"url": data_url}},
                            ],
                        }
                    ],
                },
                timeout=20,
            )
            if r.status_code == 200:
                choices = r.json().get("choices", [])
                if choices:
                    text = (choices[0].get("message", {}).get("content") or "").strip()
                    if text:
                        return f"[Vision model: {model_id}]\n{text}"
        except Exception as exc:
            logger.warning("Vision model %s failed: %s", model_id, exc)
    return None


def _extract_image(file_bytes: bytes, filename: str) -> List[Document]:
    """Validate an image, run vision model (if available) + OCR (if available) + metadata."""
    if len(file_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise ValueError(f"Image '{filename}' exceeds the {MAX_IMAGE_SIZE_BYTES // (1024*1024)}MB limit.")
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(file_bytes))
        img.verify()
        img = Image.open(io.BytesIO(file_bytes))
        width, height = img.size
        fmt = (img.format or "").lower()
        mode = img.mode
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Could not read image '{filename}': {exc}") from exc

    mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
    mime_type = mime_map.get(fmt, "image/png")

    sections: List[str] = [f"Image: {filename} ({width}x{height}, {fmt}, mode={mode})"]
    vision_desc = _vision_describe_image(file_bytes, mime_type=mime_type)
    if vision_desc:
        sections.append(f"Visual Analysis:\n{vision_desc}")

    ocr_text = _ocr_image(file_bytes)
    if ocr_text and ocr_text.strip():
        sections.append(f"OCR Text:\n{ocr_text.strip()}")

    if not vision_desc and not (ocr_text and ocr_text.strip()):
        sections.append(
            "Note: No vision-capable model is currently available on the configured Groq account "
            "and local Tesseract OCR is not installed, so only image file metadata could be extracted."
        )

    content = "\n\n".join(sections)
    return [
        Document(
            page_content=content,
            metadata={
                "source": filename,
                "doc_type": "image",
                "width": width,
                "height": height,
                "format": fmt,
                "vision_analyzed": bool(vision_desc),
                "ocr_extracted": bool(ocr_text and ocr_text.strip()),
                "page": None,
            },
        )
    ]


def _validate_and_extract_zip(file_bytes: bytes, filename: str, user_id: str, thread_id: str, _depth: int = 0) -> List[Document]:
    """Safely extract a ZIP and ingest supported, non-executable members."""
    if _depth > 2:
        raise ValueError("Nested archives are too deep (max 2 levels).")
    docs: List[Document] = []
    total = 0
    members = 0
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_MEMBERS:
                raise ValueError(f"Archive '{filename}' has too many files (>{MAX_ARCHIVE_MEMBERS}).")
            for info in infos:
                if info.is_dir():
                    continue
                name = info.filename
                # Reject path traversal / absolute paths
                if name.startswith("/") or ".." in name.replace("\\", "/").split("/"):
                    raise ValueError(f"Archive '{filename}' contains an unsafe path: {name}")
                ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
                if ext in BLOCKED_EXTS:
                    raise ValueError(f"Archive '{filename}' contains a blocked executable: {name}")
                if ext not in SUPPORTED_EXTS:
                    continue
                total += info.file_size
                if total > MAX_ARCHIVE_TOTAL_BYTES:
                    raise ValueError(f"Archive '{filename}' expands beyond the {MAX_ARCHIVE_TOTAL_BYTES // (1024*1024)}MB limit.")
                members += 1
                inner = zf.read(info)
                inner_name = f"{filename}::{name}"
                try:
                    if ext == "zip":
                        docs.extend(_validate_and_extract_zip(inner, inner_name, user_id, thread_id, _depth + 1))
                    else:
                        docs.extend(_ingest_bytes(inner, inner_name, ext))
                except ValueError:
                    raise
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Skipping archive member '%s': %s", inner_name, exc)
    except zipfile.BadZipFile as exc:
        raise ValueError(f"Could not read archive '{filename}': not a valid ZIP.") from exc
    if members == 0 and not docs:
        raise ValueError(f"Archive '{filename}' contained no supported files.")
    return docs


def _ingest_bytes(file_bytes: bytes, filename: str, ext: str) -> List[Document]:
    """Dispatch a single file (already validated ext) to the right extractor."""
    if ext == "pdf":
        return _extract_pdf(file_bytes, filename)
    if ext == "docx":
        return _extract_docx(file_bytes, filename)
    if ext in IMAGE_EXTS:
        return _extract_image(file_bytes, filename)
    if ext == "csv":
        return _extract_csv(file_bytes, filename)
    if ext == "xlsx":
        return _extract_xlsx(file_bytes, filename)
    if ext in PRESENT_EXTS:
        return _extract_pptx(file_bytes, filename)
    if ext == "ipynb":
        return _extract_ipynb(file_bytes, filename)
    if ext in TEXT_EXTS:
        return _extract_text_like(file_bytes, filename, ext)
    raise ValueError(f"Unsupported file format '.{ext}' for '{filename}'.")


def ingest_document(
    file_bytes: bytes,
    user_id: str,
    thread_id: str,
    filename: Optional[str] = None,
) -> dict:
    """
    Load, split, embed, and store a document (PDF, DOCX, TXT, Markdown) for a
    specific (user, thread).
    Appends document chunks to any existing conversation FAISS index instead
    of replacing it.
    Persists the resulting unified FAISS index and metadata to disk so it survives restarts.
    Prevents duplicate ingestion using SHA-256 content hashes.
    """
    if not file_bytes:
        raise ValueError("No bytes received for ingestion.")

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            f"File '{filename}' exceeds maximum allowed size of {MAX_FILE_SIZE_BYTES // (1024*1024)}MB."
        )

    target_filename = (filename or "document.txt").strip()
    ext = target_filename.rsplit(".", 1)[-1].lower() if "." in target_filename else ""
    if ext == "markdown":
        ext = "md"
    if ext not in SUPPORTED_EXTS:
        raise ValueError(
            f"Unsupported file format '.{ext}' for '{target_filename}'. Supported: "
            "documents (pdf, docx), images (jpg, png, webp…), spreadsheets (csv, xlsx), "
            "presentations (pptx), data/code (txt, md, json, py, ipynb, html, xml, sql…), "
            "archives (zip)."
        )
    if ext in IMAGE_EXTS and len(file_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise ValueError(
            f"Image '{target_filename}' exceeds the {MAX_IMAGE_SIZE_BYTES // (1024*1024)}MB limit."
        )

    key = _composite(user_id, thread_id)
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    # ── Check for existing index to avoid redundant re-embedding ──
    existing_meta = get_retriever_meta(user_id, thread_id)
    for doc_meta in existing_meta:
        is_same_hash = doc_meta.get("content_hash") == file_hash
        is_same_name = doc_meta.get("filename") == target_filename and doc_meta.get("chunks", 0) > 0
        if is_same_hash or is_same_name:
            # Ensure retriever is active in memory
            retriever = get_retriever(user_id, thread_id)
            if retriever is not None:
                logger.info(
                    "Document '%s' already indexed for %s (hash=%s). Reusing index without re-embedding.",
                    target_filename, key, file_hash[:8],
                )
                return doc_meta

    embeddings = get_embeddings()

    # ── Step 1: Extract Document objects based on file type ──
    if ext in ARCHIVE_EXTS:
        docs = _validate_and_extract_zip(file_bytes, target_filename, user_id, thread_id)
    else:
        docs = _ingest_bytes(file_bytes, target_filename, ext)

    # ── Step 2: Split into chunks ──
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\n\n", "\n", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    if not chunks:
        raise ValueError(f"'{target_filename}' produced no text chunks after splitting.")

    # Ensure metadata on all chunks
    for i, c in enumerate(chunks):
        c.metadata["source"] = target_filename
        c.metadata["doc_type"] = ext
        if ext != "pdf":
            c.metadata["page"] = None
        c.metadata["chunk_id"] = i

    # ── Step 3: Build or extend FAISS index incrementally ──
    try:
        existing_vs = load_vector_store(user_id, thread_id)
        if existing_vs is not None:
            existing_vs.add_documents(chunks)
            vector_store = existing_vs
            logger.info("Appended %d chunks from '%s' to existing FAISS index for %s", len(chunks), target_filename, key)
        else:
            vector_store = FAISS.from_documents(chunks, embeddings)
            logger.info("Created new FAISS index with %d chunks from '%s' for %s", len(chunks), target_filename, key)
    except Exception as faiss_exc:
        logger.error("FAISS indexing failed for '%s': %s", target_filename, faiss_exc)
        raise ValueError(f"Failed to build search index for '{target_filename}': {faiss_exc}") from faiss_exc

    # Cache in memory
    _VECTOR_STORES[key] = vector_store
    retriever = vector_store.as_retriever(
        search_type="similarity", search_kwargs={"k": 6}
    )
    _RETRIEVERS[key] = retriever

    meta = {
        "filename": target_filename,
        "doc_type": ext,
        "documents": len(docs),
        "non_empty_pages": len(docs) if ext == "pdf" else 1,
        "chunks": len(chunks),
        "content_hash": file_hash,
    }

    # Update metadata list (avoid duplicates: remove previous record for same filename or hash if any)
    meta_list = [
        m for m in get_retriever_meta(user_id, thread_id)
        if m.get("filename") != target_filename and m.get("content_hash") != file_hash
    ]
    meta_list.append(meta)
    _RETRIEVER_META[key] = meta_list

    # ── Step 4: Persist to disk ──
    try:
        save_vector_store(vector_store, user_id, thread_id, meta_list)
    except Exception as save_exc:
        logger.error("Failed to persist vector store to disk: %s", save_exc)

    logger.info(
        "Document ingested OK for %s: '%s' (%s, %d chunks)",
        key, meta["filename"], meta["doc_type"], meta["chunks"],
    )
    return meta


def ingest_pdf(
    file_bytes: bytes,
    user_id: str,
    thread_id: str,
    filename: Optional[str] = None,
) -> dict:
    """
    Backward-compatible wrapper around ingest_document for PDF files.
    Preserves exact function signature and return structure.
    """
    return ingest_document(
        file_bytes=file_bytes,
        user_id=user_id,
        thread_id=thread_id,
        filename=filename or "document.pdf",
    )


# ---------------------------------------------------------------------------
# Tool: DuckDuckGo web search — structured results (title + link + snippet)
# ---------------------------------------------------------------------------
# A plain DuckDuckGoSearchRun only returns a blob of concatenated snippet
# text with no links, so answers could never cite real sources. This wraps
# the same underlying API but keeps titles/links so agents can present and
# cite sources instead of just paraphrasing search text.
# ---------------------------------------------------------------------------

@tool
def duckduckgo_search(query: str) -> dict:
    """
    Search the live web via a robust multi-provider pipeline (DuckDuckGo,
    Wikipedia, optional Tavily) with query cleanup, retries and a real
    `attempts` log. Returns {results:[{title,url,link,domain,snippet,published,
    content}], provider, attempts, latency_ms}. Never raises.
    """
    return _web_search(query)


# Backward-compatible alias — used throughout this module's tool lists.
search_tool = duckduckgo_search


# ---------------------------------------------------------------------------
# Tool: Calculator
# ---------------------------------------------------------------------------

@tool
def calculator(first_num: float, second_num: float, operation: str) -> dict:
    """
    Perform a basic arithmetic operation on two numbers.
    Supported operations: add, sub, mul, div
    """
    try:
        if operation == "add":
            result = first_num + second_num
        elif operation == "sub":
            result = first_num - second_num
        elif operation == "mul":
            result = first_num * second_num
        elif operation == "div":
            if second_num == 0:
                return {"error": "Division by zero is not allowed"}
            result = first_num / second_num
        else:
            return {"error": f"Unsupported operation '{operation}'"}

        return {
            "first_num": first_num,
            "second_num": second_num,
            "operation": operation,
            "result": result,
        }
    except Exception as exc:
        return {"error": str(exc)}


# ---------------------------------------------------------------------------
# Tool: Stock price (Alpha Vantage — optional key)
# ---------------------------------------------------------------------------

@tool
def get_stock_price(symbol: str) -> dict:
    """
    Fetch the latest stock price for a given symbol (e.g. 'AAPL', 'TSLA').
    Requires ALPHAVANTAGE_API_KEY in the environment.
    """
    api_key = settings.alphavantage_api_key
    if not api_key:
        return {
            "error": (
                "ALPHAVANTAGE_API_KEY is not configured. "
                "Stock lookup is unavailable."
            ),
            "symbol": symbol,
        }

    url = (
        "https://www.alphavantage.co/query"
        f"?function=GLOBAL_QUOTE&symbol={symbol}&apikey={api_key}"
    )
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        return {"error": str(exc), "symbol": symbol}


# ---------------------------------------------------------------------------
# Tool: RAG retrieval (requires a pre-indexed document)
# ---------------------------------------------------------------------------

def retrieve_relevant_passages(
    user_id: str,
    thread_id: str,
    query: str,
    k: int = 6,
    max_distance: Optional[float] = 1.65,
) -> dict[str, Any]:
    """
    Retrieve, deduplicate, and relevance-score FAISS passages for (user_id, thread_id).
    Preserves original document metadata and treats content as untrusted data.
    """
    if not user_id or not thread_id:
        return {
            "error": "Missing user_id or thread_id for document retrieval.",
            "query": query,
            "passages": [],
            "source_files": [],
        }

    retriever = get_retriever(user_id, thread_id)
    if retriever is None:
        return {
            "error": "No document indexed for this conversation. Upload a file first (PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, images, code, or ZIP).",
            "query": query,
            "passages": [],
            "source_files": [],
        }

    vector_store = getattr(retriever, "vectorstore", None)
    raw_pairs: list[tuple[Document, Optional[float]]] = []
    if vector_store is not None and hasattr(vector_store, "similarity_search_with_score"):
        for doc, score in vector_store.similarity_search_with_score(query, k=max(k * 2, 10)):
            raw_pairs.append((doc, float(score)))
    else:
        for doc in retriever.invoke(query):
            raw_pairs.append((doc, None))

    seen_fingerprints: set[str] = set()
    passages: list[dict[str, Any]] = []
    filtered_low_relevance = 0

    for doc, score in raw_pairs:
        if max_distance is not None and score is not None and score > max_distance:
            filtered_low_relevance += 1
            continue
        content_clean = sanitize_untrusted_text(doc.page_content)
        if not content_clean:
            continue
        fingerprint = " ".join(content_clean.split()).lower()[:240]
        page = doc.metadata.get("page")
        source = doc.metadata.get("source") or doc.metadata.get("filename") or "document"
        dedup_key = f"{source}|{page}|{fingerprint}"
        if dedup_key in seen_fingerprints:
            continue
        seen_fingerprints.add(dedup_key)

        relevance_score = round(1.0 / (1.0 + max(0.0, score)), 4) if score is not None else None
        passages.append(
            {
                "content": content_clean,
                "source": source,
                # PyPDFLoader pages are 0-indexed internally — show human page numbers (1-indexed).
                "page": (page + 1) if isinstance(page, int) else None,
                "doc_type": doc.metadata.get("doc_type") or "unknown",
                "relevance_score": relevance_score,
                "untrusted_data": True,
            }
        )
        if len(passages) >= k:
            break

    return {
        "query": query,
        "passages": passages,
        "filtered_low_relevance": filtered_low_relevance,
        "source_files": [
            m.get("filename") for m in get_retriever_meta(user_id, thread_id)
        ],
    }


@tool
def rag_tool(
    query: str,
    state: Annotated[Optional[dict], InjectedState] = None,
    user_id: Annotated[str, InjectedToolArg] = "",
    thread_id: Annotated[str, InjectedToolArg] = "",
) -> dict:
    """
    Retrieve relevant passages from uploaded documents (PDF, DOCX, TXT, Markdown)
    for this conversation. Server-side state binds user_id and thread_id automatically.
    Each passage includes its source filename, human page number (when available),
    and relevance score so answers can cite the exact source.
    """
    bound_user = (state or {}).get("user_id") or user_id
    bound_thread = (state or {}).get("thread_id") or thread_id
    try:
        return retrieve_relevant_passages(bound_user, bound_thread, query)
    except Exception as exc:
        logger.error("RAG retrieval error: %s", exc)
        return {"error": str(exc), "query": query, "passages": []}


# ---------------------------------------------------------------------------
# Tool collections for each agent
# ---------------------------------------------------------------------------

RESEARCH_TOOLS = [search_tool, get_stock_price, calculator]
RAG_TOOLS = [rag_tool, search_tool, calculator]
CODING_TOOLS = [calculator]
GENERAL_TOOLS = [search_tool, calculator]

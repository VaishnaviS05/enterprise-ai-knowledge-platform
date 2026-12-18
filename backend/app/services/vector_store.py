import logging
import hashlib
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status

from app.config.settings import settings


logger = logging.getLogger(__name__)


def _collection_name(model_name: str | None = None) -> str:
    model_name = model_name or settings.EMBEDDING_MODEL
    suffix = hashlib.sha256(model_name.encode("utf-8")).hexdigest()[:12]
    return f"{settings.CHROMA_COLLECTION}_{suffix}"


def _ensure_ai_configured() -> None:
    if not settings.AI_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI features are disabled. Set AI_ENABLED=true to enable them.",
        )
    if not settings.OPENAI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI features require OPENAI_API_KEY configuration.",
        )


def get_embeddings() -> Any:
    _ensure_ai_configured()
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )


def get_vector_store() -> Any:
    _ensure_ai_configured()
    from langchain_chroma import Chroma

    store_options: dict[str, Any] = {
        "collection_name": _collection_name(),
        "embedding_function": get_embeddings(),
    }
    if settings.CHROMA_HOST:
        import chromadb

        client = chromadb.HttpClient(
            host=settings.CHROMA_HOST,
            port=settings.CHROMA_PORT,
        )
        store_options["client"] = client
    else:
        store_options["persist_directory"] = settings.CHROMA_PERSIST_DIRECTORY
    return Chroma(**store_options)


def chunk_metadata(document: Any, chunk: Any) -> dict[str, str | int]:
    metadata: dict[str, str | int] = {
        "document_id": str(document.id),
        "uploaded_by": str(document.uploaded_by),
        "filename": document.original_filename,
        "file_type": document.file_type,
        "chunk_index": chunk.chunk_index,
        "start_char": chunk.start_char,
        "end_char": chunk.end_char,
        "embedding_model": settings.EMBEDDING_MODEL,
        "content_type": getattr(chunk, "content_type", "text"),
    }
    if chunk.page_number is not None:
        metadata["page_number"] = chunk.page_number
    section_heading = getattr(chunk, "section_heading", None)
    if section_heading:
        metadata["section_heading"] = section_heading
    if document.category:
        metadata["category"] = document.category
    if document.department:
        metadata["department"] = document.department
    return metadata


def index_document_chunks(document: Any) -> int:
    chunks = document.chunks
    if not chunks:
        raise ValueError("A document must contain chunks before it can be indexed.")
    store = get_vector_store()
    ids = [str(chunk.id) for chunk in chunks]
    store.add_texts(
        texts=[chunk.text for chunk in chunks],
        metadatas=[chunk_metadata(document, chunk) for chunk in chunks],
        ids=ids,
    )
    return len(ids)


def delete_document_vectors(
    chunk_ids: list[UUID],
    *,
    embedding_model: str | None = None,
) -> None:
    if not chunk_ids:
        return
    import chromadb

    client = (
        chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        if settings.CHROMA_HOST
        else chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIRECTORY)
    )
    collection = client.get_or_create_collection(
        name=_collection_name(embedding_model)
    )
    collection.delete(ids=[str(chunk_id) for chunk_id in chunk_ids])


def search_document_vectors(
    question: str,
    *,
    user_id: UUID,
    is_admin: bool,
    document_ids: list[UUID],
    limit: int,
) -> list[tuple[Any, float]]:
    store = get_vector_store()
    predicates: list[dict[str, Any]] = [
        {"embedding_model": settings.EMBEDDING_MODEL}
    ]
    if not is_admin:
        predicates.append({"uploaded_by": str(user_id)})
    if document_ids:
        predicates.append(
            {"document_id": {"$in": [str(document_id) for document_id in document_ids]}}
        )
    metadata_filter: dict[str, Any]
    if len(predicates) == 1:
        metadata_filter = predicates[0]
    else:
        metadata_filter = {"$and": predicates}
    return store.similarity_search_with_relevance_scores(
        question,
        k=limit,
        filter=metadata_filter,
    )


def sources_from_results(results: list[tuple[Any, float]]) -> list[dict[str, Any]]:
    sources = []
    for document, score in results:
        metadata = document.metadata
        sources.append(
            {
                "document_id": metadata["document_id"],
                "filename": metadata["filename"],
                "page_number": metadata.get("page_number"),
                "chunk_index": metadata["chunk_index"],
                "excerpt": document.page_content[:1200],
                "relevance": round(float(score), 4),
            }
        )
    return sources

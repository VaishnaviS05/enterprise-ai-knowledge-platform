from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.config.settings import settings
from app.database.session import get_db
from app.models.chat import ChatConversation, ChatMessage
from app.models.document import Document
from app.models.user import User
from app.schemas.ai import ChatRequest
from app.services.ai_service import (
    INSUFFICIENT_CONTEXT_ANSWER,
    MINIMUM_RELEVANCE_SCORE,
    answer_with_context,
)
from app.services.platform_service import record_audit_event
from app.services.vector_store import search_document_vectors, sources_from_results


router = APIRouter(prefix="/chat", tags=["AI chat"])


def _accessible_documents(
    db: Session,
    current_user: User,
    document_ids: list[UUID],
) -> list[Document]:
    statement = db.query(Document).filter(
        Document.processing_status == "completed",
        Document.embedding_status == "completed",
        Document.embedding_model == settings.EMBEDDING_MODEL,
    )
    if current_user.role != "admin":
        statement = statement.filter(Document.uploaded_by == current_user.id)
    if document_ids:
        statement = statement.filter(Document.id.in_(document_ids))
    documents = statement.all()
    if document_ids and {item.id for item in documents} != set(document_ids):
        raise HTTPException(
            status_code=404,
            detail="One or more requested documents are not available",
        )
    return documents


@router.get("/conversations")
def list_conversations(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination values")
    conversations = (
        db.query(ChatConversation)
        .filter(ChatConversation.user_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": item.id,
            "title": item.title,
            "document_ids": item.document_ids,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
        }
        for item in conversations
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == current_user.id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "id": conversation.id,
        "title": conversation.title,
        "document_ids": conversation.document_ids,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [
            {
                "id": item.id,
                "role": item.role,
                "content": item.content,
                "sources": item.sources,
                "created_at": item.created_at,
            }
            for item in messages
        ],
    }


@router.post("/message")
def send_chat_message(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be blank")

    conversation = None
    selected_ids = payload.document_ids
    if payload.conversation_id:
        conversation = (
            db.query(ChatConversation)
            .filter(
                ChatConversation.id == payload.conversation_id,
                ChatConversation.user_id == current_user.id,
            )
            .first()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if not selected_ids:
            selected_ids = [UUID(value) for value in conversation.document_ids]

    documents = _accessible_documents(db, current_user, selected_ids)
    if conversation is None:
        conversation = ChatConversation(
            user_id=current_user.id,
            title=question[:200],
            document_ids=[str(item) for item in selected_ids],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    previous_messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(12)
        .all()
    )
    history = [
        ("human" if message.role == "user" else "ai", message.content)
        for message in reversed(previous_messages)
    ]
    user_message = ChatMessage(
        conversation_id=conversation.id,
        role="user",
        content=question,
        sources=[],
    )
    db.add(user_message)
    db.commit()

    retrieved = []
    if documents:
        retrieved = search_document_vectors(
            question,
            user_id=current_user.id,
            is_admin=current_user.role == "admin",
            document_ids=[item.id for item in documents],
            limit=6,
        )
    answer = answer_with_context(question, retrieved, history)
    relevant = [
        result
        for result in retrieved
        if result[1] >= MINIMUM_RELEVANCE_SCORE
    ]
    sources = sources_from_results(relevant)
    if not documents:
        answer = INSUFFICIENT_CONTEXT_ANSWER

    assistant_message = ChatMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        sources=sources,
        source_count=len(sources),
    )
    db.add(assistant_message)
    conversation.updated_at = user_message.created_at
    db.commit()
    db.refresh(assistant_message)
    record_audit_event(
        db,
        action="chat.message",
        actor_user_id=current_user.id,
        target_type="conversation",
        target_id=conversation.id,
        details={"source_count": len(sources)},
    )
    return {
        "conversation_id": conversation.id,
        "message": {
            "id": assistant_message.id,
            "role": assistant_message.role,
            "content": assistant_message.content,
            "sources": assistant_message.sources,
            "created_at": assistant_message.created_at,
        },
    }


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == current_user.id,
        )
        .first()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conversation)
    db.commit()
    record_audit_event(
        db,
        action="chat.conversation_deleted",
        actor_user_id=current_user.id,
        target_type="conversation",
        target_id=conversation_id,
    )

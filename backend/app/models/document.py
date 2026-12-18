from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Boolean,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.base import Base


class Document(Base):
    """
    Document model.
    Stores uploaded document metadata.
    """

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("file_size > 0", name="ck_documents_positive_file_size"),
        CheckConstraint(
            "file_type IN ('pdf', 'docx', 'txt', 'xlsx', 'csv')",
            name="ck_documents_supported_file_type",
        ),
        CheckConstraint(
            "processing_status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_documents_valid_processing_status",
        ),
        CheckConstraint(
            "embedding_status IN ('pending', 'completed', 'failed')",
            name="ck_documents_valid_embedding_status",
        ),
        Index("ix_documents_uploaded_by_created_at", "uploaded_by", "created_at"),
        Index("ix_documents_created_at", "created_at"),
        Index("ix_documents_file_type_created_at", "file_type", "created_at"),
        Index(
            "ix_documents_search_text",
            text(
                "to_tsvector('simple'::regconfig, "
                "(COALESCE(original_filename, ''::character varying)::text || "
                "' '::text) || COALESCE(extracted_text, ''::text))"
            ),
            postgresql_using="gin",
        ),
    )

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        index=True,
    )

    filename = Column(
        String(255),
        nullable=False,
    )

    original_filename = Column(
        String(255),
        nullable=False,
    )

    file_type = Column(
        String(50),
        nullable=False,
    )

    file_size = Column(
        Integer,
        nullable=False,
    )

    file_path = Column(
        String(500),
        nullable=False,
    )

    extracted_text = Column(
        Text,
        nullable=True,
    )

    processing_status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    processing_error = Column(
        Text,
        nullable=True,
    )

    embedding_status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    embedding_model = Column(String(200), nullable=True)

    embedding_error = Column(Text, nullable=True)

    ocr_used = Column(Boolean, nullable=False, default=False, server_default="false")

    category = Column(String(100), nullable=True, index=True)

    department = Column(String(100), nullable=True, index=True)

    processed_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    uploaded_by = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationship with User
    uploader = relationship(
        "User",
        back_populates="documents",
    )
    chunks = relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.chunk_index",
    )
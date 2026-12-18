from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    """
    Schema returned by the API.
    """

    id: UUID
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    uploaded_by: UUID
    created_at: datetime
    extracted_text: Optional[str] = None
    processing_status: str
    processing_error: Optional[str] = None
    processed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
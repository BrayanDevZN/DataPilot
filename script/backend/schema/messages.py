"""Schemas for message routes."""

import json
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .common import StrictSchema

# data:image/jpeg;base64,... or data:audio/webm;codecs=opus;base64,...
DATA_URL = r"^data:(image/(png|jpeg|webp|gif)|audio/(webm|ogg|mp4|mpeg|wav|x-m4a))(;[A-Za-z0-9=._+-]+)*;base64,[A-Za-z0-9+/=]+$"
IMAGE_URL = r"^data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$"
IMAGE_MAX = 600_000  # a 1024px JPEG as a data URL
AUDIO_MAX = 1_500_000  # about two minutes of speech
MAX_ATTACHMENTS = 5

ImageData = Annotated[str, Field(max_length=IMAGE_MAX, pattern=IMAGE_URL)]


class Attachment(StrictSchema):
    kind: Literal["image", "audio"]
    data: str = Field(max_length=AUDIO_MAX, pattern=DATA_URL)
    name: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def kind_matches_data(self):
        if not self.data.startswith(f"data:{self.kind}/"):
            raise ValueError("the attachment data does not match its kind")
        if self.kind == "image" and len(self.data) > IMAGE_MAX:
            raise ValueError("the image is too large")
        return self


class MessageCreate(StrictSchema):
    conversation_id: int = Field(gt=0)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=100_000)
    attachments: list[Attachment] = Field(default_factory=list, max_length=MAX_ATTACHMENTS)

    @model_validator(mode="after")
    def total_size(self):
        if sum(len(item.data) for item in self.attachments) > 3_000_000:
            raise ValueError("the attachments are too large")
        return self

    def attachments_json(self) -> str | None:
        """What goes in the attachments column."""
        return json.dumps([item.model_dump() for item in self.attachments], ensure_ascii=False) if self.attachments else None


class MessageUpdate(StrictSchema):
    role: Literal["user", "assistant"] | None = None
    content: str | None = Field(default=None, min_length=1, max_length=100_000)

    @model_validator(mode="after")
    def reject_null_fields(self):
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

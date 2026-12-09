"""Schemas for data-source routes."""

from pydantic import Field, model_validator

from .common import StrictSchema


class DataSourceUpdate(StrictSchema):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    refresh_interval_days: int | None = Field(default=None, ge=1, le=3650)

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self

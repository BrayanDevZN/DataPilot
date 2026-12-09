"""Reads an uploaded dataset (CSV, JSON, Excel or Parquet) into rows."""

import asyncio
import csv
import io
import json
from dataclasses import dataclass
from typing import Any

import polars as pl

from script.backend.exceptions import IngestionError
from script.backend.logs import logger

MAX_FILE_BYTES = 25 * 1024 * 1024
EXTENSIONS = (".csv", ".json", ".xlsx", ".xls", ".parquet")


@dataclass(frozen=True)
class Snapshot:
    rows: list[dict[str, Any]]
    row_count: int
    column_count: int


class FileReader:
    async def read(self, filename: str, content: bytes) -> Snapshot:
        """The rows of the file; raises IngestionError when it is empty, too big, unsupported or unreadable."""
        return await asyncio.to_thread(self._read, filename, content)

    def _read(self, filename: str, content: bytes) -> Snapshot:
        extension = self._extension(filename)
        if not content:
            raise IngestionError("The file is empty")
        if len(content) > MAX_FILE_BYTES:
            raise IngestionError(f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MiB")
        try:
            frame = self._frame(extension, content)
        except IngestionError:
            raise
        except Exception as error:
            logger.error(f"Failed to read the dataset ({type(error).__name__})")
            raise IngestionError("The file could not be read") from error
        if frame.width == 0 or frame.height == 0:
            raise IngestionError("The file has no columns or no rows")
        rows = json.loads(json.dumps(frame.to_dicts(), default=str, ensure_ascii=False))
        return Snapshot(rows, frame.height, frame.width)

    @staticmethod
    def _extension(filename: str) -> str:
        name = str(filename or "").strip().lower()
        for extension in EXTENSIONS:
            if name.endswith(extension):
                return extension
        raise IngestionError("Unsupported file type; use CSV, JSON, XLS, XLSX or Parquet")

    def _frame(self, extension: str, content: bytes) -> pl.DataFrame:
        if extension == ".csv":
            return self._csv(content)
        if extension == ".json":
            return self._json(content)
        if extension == ".parquet":
            return pl.read_parquet(io.BytesIO(content))
        return pl.read_excel(io.BytesIO(content))

    @staticmethod
    def _csv(content: bytes) -> pl.DataFrame:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        try:
            separator = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            separator = ","
        return pl.read_csv(io.StringIO(text), separator=separator, infer_schema_length=10_000, try_parse_dates=True)

    @staticmethod
    def _json(content: bytes) -> pl.DataFrame:
        try:
            payload = json.loads(content.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise IngestionError("The JSON file is invalid") from error
        if isinstance(payload, dict):
            lists = [payload[key] for key in ("data", "items", "rows", "results") if isinstance(payload.get(key), list)]
            payload = lists[0] if lists else [payload]
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise IngestionError("The JSON file must be a list of objects")
        return pl.from_dicts(payload, infer_schema_length=None)

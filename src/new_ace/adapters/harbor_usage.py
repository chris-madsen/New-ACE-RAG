"""Strict decoding at the Harbor aggregate receipt boundary."""
from typing import final

from pydantic import BaseModel, ConfigDict, Field

from new_ace.domain.usage import KnownCache, UnknownCache, Usage


@final
class _Receipt(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")
    n_input_tokens: int = Field(ge=0)
    n_output_tokens: int = Field(ge=0)
    n_cache_tokens: int | None = Field(ge=0)


@final
class _Observation(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)
    tokens: _Receipt


@final
class _Evidence(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)
    observed: _Observation


def _to_usage(receipt: _Receipt) -> Usage:
    cache = (UnknownCache() if receipt.n_cache_tokens is None
             else KnownCache(receipt.n_cache_tokens))
    return Usage(receipt.n_input_tokens, receipt.n_output_tokens, cache)


class HarborUsageReader:
    def read(self, raw: object) -> Usage:
        return _to_usage(_Receipt.model_validate(raw))

    def read_evidence(self, raw_json: str) -> Usage:
        return _to_usage(_Evidence.model_validate_json(raw_json).observed.tokens)

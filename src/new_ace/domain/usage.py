"""Provider-independent token observations, not cost or quality certification."""
from dataclasses import dataclass
from typing import Protocol, assert_never, cast, final

import icontract


@final
@dataclass(frozen=True, slots=True)
class KnownCache:
    tokens: int

    def __post_init__(self) -> None:
        if type(self.tokens) is not int or self.tokens < 0:
            raise ValueError("invalid cached input count")


@final
@dataclass(frozen=True, slots=True)
class UnknownCache:
    """No cache breakdown was observed; not equivalent to zero."""


type Cache = KnownCache | UnknownCache


def _nonnegative_result(result: int) -> bool:
    return result >= 0


@final
@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int
    cache: Cache

    def __post_init__(self) -> None:
        for count in (self.input_tokens, self.output_tokens):
            if type(count) is not int or count < 0:
                raise ValueError("invalid token count")
        if not isinstance(cast(object, self.cache), (KnownCache, UnknownCache)):
            raise ValueError("invalid cache observation")
        if isinstance(self.cache, KnownCache) and self.cache.tokens > self.input_tokens:
            raise ValueError("cache is a subset of input")

    @property
    @icontract.ensure(_nonnegative_result)
    def total(self) -> int:
        return self.input_tokens + self.output_tokens

    def uncached_input(self) -> int | None:
        match self.cache:
            case KnownCache(tokens):
                return self.input_tokens - tokens
            case UnknownCache():
                return None
            case _:
                assert_never(self.cache)


class UsageReader(Protocol):
    def read(self, raw: object) -> Usage: ...

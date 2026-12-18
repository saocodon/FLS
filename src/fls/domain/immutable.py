"""Small immutable, pickle-friendly mapping for domain snapshots."""
from collections.abc import Iterator, Mapping
from types import MappingProxyType
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class FrozenMapping(Mapping[K, V], Generic[K, V]):
    __slots__ = ("_items", "_dict")

    def __init__(self, values=()):
        source = dict(values)
        object.__setattr__(self, "_items", tuple(source.items()))
        object.__setattr__(self, "_dict", MappingProxyType(source))

    def __setattr__(self, name, value):
        raise AttributeError("FrozenMapping is immutable")

    def __getitem__(self, key: K) -> V:
        return self._dict[key]

    def __iter__(self) -> Iterator[K]:
        return iter(self._dict)

    def __len__(self) -> int:
        return len(self._dict)

    def __reduce__(self):
        return type(self), (self._items,)

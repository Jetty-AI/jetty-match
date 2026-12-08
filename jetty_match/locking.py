"""One re-entrant lock per object, so a shared store or engine is safe across API worker threads."""
from __future__ import annotations

import functools
import inspect
from typing import Any, Callable


def _locked(fn: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(fn)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        with self.lock:
            return fn(self, *args, **kwargs)
    return wrapper


def synchronized(cls: Any) -> Any:
    """Run every method of the class, except dunders, while holding self.lock."""
    for name, fn in list(vars(cls).items()):
        if inspect.isfunction(fn) and not (name.startswith("__") and name.endswith("__")):
            setattr(cls, name, _locked(fn))
    return cls

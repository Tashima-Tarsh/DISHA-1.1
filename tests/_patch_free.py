"""Mock-free stand-in for unittest.mock.patch used by the test suite.

Supports the patterns actually used in this repo:
    patch("module.attr", value)          -> setattr then restore
    patch.object(obj, "attr", value)     -> setattr then restore
    patch.object(obj, "attr", return_value=X) -> callable returning X
    patch.object(obj, "attr", side_effect=E)  -> callable raising E
    patch.dict(os.environ, {...})        -> env var update then restore
    patch.dict(sys.modules, {...})       -> sys.modules update then restore
"""
import os
import sys

_MISSING = object()


class _Stub:
    """A minimal callable stand-in for unittest.mock.Mock."""

    def __init__(self, return_value=_MISSING, side_effect=_MISSING):
        self.return_value = return_value
        self.side_effect = side_effect
        self.call_args = None
        self.call_count = 0

    def __call__(self, *args, **kwargs):
        self.call_args = (args, kwargs)
        self.call_count += 1
        if self.side_effect is not _MISSING:
            raise self.side_effect
        return self.return_value

    def assert_called_once(self):
        assert self.call_count == 1, f"expected 1 call, got {self.call_count}"

    def assert_called_once_with(self, *args, **kwargs):
        self.assert_called_once()
        assert self.call_args == (args, kwargs), (
            f"expected call {args!r} {kwargs!r}, got {self.call_args!r}"
        )

    def assert_not_called(self):
        assert self.call_count == 0, f"expected 0 calls, got {self.call_count}"


class patch:
    def __init__(self, target, new=_MISSING, **kwargs):
        self._target = target
        self._new = new
        self._kwargs = kwargs
        self._orig = _MISSING

    def _resolve(self):
        if isinstance(self._target, tuple):
            return self._target[0], self._target[1]
        if isinstance(self._target, str) and "." in self._target:
            mod_name, _, attr = self._target.rpartition(".")
            mod = sys.modules.get(mod_name)
            if mod is None:
                import importlib
                mod = importlib.import_module(mod_name)
            return mod, attr
        return None, None

    def __enter__(self):
        obj, attr = self._resolve()
        if attr is not None:
            self._orig = getattr(obj, attr, _MISSING)
            replacement = _replacement_value(self._new, self._kwargs)
            setattr(obj, attr, replacement)
            return replacement
        if hasattr(self._target, "get") and hasattr(self._target, "update"):
            values = self._new if self._new is not _MISSING else self._kwargs
            self._orig = {k: self._target.get(k, _MISSING) for k in values}
            self._target.update(values)
            return self
        return self

    def __exit__(self, *exc):
        obj, attr = self._resolve()
        if attr is not None:
            if self._orig is _MISSING:
                delattr(obj, attr)
            else:
                setattr(obj, attr, self._orig)
        elif hasattr(self._target, "get") and hasattr(self._target, "pop"):
            for k, v in self._orig.items():
                if v is _MISSING:
                    self._target.pop(k, None)
                else:
                    self._target[k] = v


def _replacement_value(new, kwargs):
    if new is not _MISSING:
        return new
    if "return_value" in kwargs:
        return _Stub(return_value=kwargs["return_value"])
    if "side_effect" in kwargs:
        return _Stub(side_effect=kwargs["side_effect"])
    return _Stub()


patch.dict = staticmethod(
    lambda dictionary, values=None, **kwargs: patch(dictionary, new=values or kwargs)
)
patch.object = staticmethod(
    lambda obj, attr, new=_MISSING, **kwargs: patch((obj, attr), new=new, **kwargs)
)

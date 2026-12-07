"""Data-independent execution contracts; never labels forecasts calibrated."""
from __future__ import annotations
import json
from importlib.resources import files
from dataclasses import dataclass, field
from typing import Any, Mapping
from .models import MODELS


def catalog() -> dict:
    data = json.loads(files(__package__).joinpath('model_registry.json').read_text(encoding='utf-8'))
    entries = data['models']
    ids = [m['id'] for m in entries]
    if len(set(ids)) != len(ids) or set(ids) != set(MODELS):
        raise RuntimeError('Registry/kernel mismatch')
    deps = {m['id']: set(m['depends_on']) for m in entries}
    resolved = set()
    while deps:
        ready = {k for k,v in deps.items() if v <= resolved}
        if not ready:
            raise RuntimeError('Registry dependency cycle or unknown ID')
        resolved.update(ready)
        deps = {k:v for k,v in deps.items() if k not in ready}
    return data


@dataclass(frozen=True)
class Ref:
    node: str
    path: tuple[Any, ...] = ()


@dataclass(frozen=True)
class Call:
    model_id: str
    args: tuple[Any, ...] = ()
    kwargs: Mapping[str, Any] = field(default_factory=dict)


def _refs(value):
    if isinstance(value, Ref):
        yield value.node
    elif isinstance(value, (tuple, list)):
        for x in value: yield from _refs(x)
    elif isinstance(value, dict):
        for x in value.values(): yield from _refs(x)


def _resolve(value, outputs):
    if isinstance(value, Ref):
        result = outputs[value.node]
        for key in value.path: result = result[key]
        return result
    if isinstance(value, tuple): return tuple(_resolve(x, outputs) for x in value)
    if isinstance(value, list): return [_resolve(x, outputs) for x in value]
    if isinstance(value, dict): return {k:_resolve(v, outputs) for k,v in value.items()}
    return value


def execute(calls: Mapping[str, Call]) -> dict:
    """Run trusted local Python calls. No remote arbitrary code execution."""
    catalog()
    if not calls or len(calls) > 256: raise ValueError('Expected 1-256 calls')
    dependencies = {}
    for name, call in calls.items():
        if not isinstance(name, str) or not name or not isinstance(call, Call) or call.model_id not in MODELS:
            raise ValueError('Invalid call')
        dependencies[name] = set(_refs(call.args)) | set(_refs(dict(call.kwargs)))
        if not dependencies[name] <= calls.keys(): raise ValueError('Unknown reference')
    order = []
    while dependencies:
        ready = [k for k,v in dependencies.items() if v <= set(order)]
        if not ready: raise ValueError('Execution dependency cycle')
        order.extend(ready)
        dependencies = {k:v for k,v in dependencies.items() if k not in ready}
    outputs = {}
    for name in order:
        call = calls[name]
        outputs[name] = MODELS[call.model_id](*_resolve(call.args, outputs), **_resolve(dict(call.kwargs), outputs))
    return {'status':'EXECUTED_UNCALIBRATED', 'order':order, 'outputs':outputs}

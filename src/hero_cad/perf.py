"""Opt-in local timing spans, separate from documents and application settings.

HERO_PROFILE=/path/to/timings.jsonl writes one JSON record per completed span.
Without that variable or an explicit capture_timings block, profiling is off.
Records contain phase names, duration and scalar labels only, never geometry.
Phase durations are inclusive: nested spans must not be added as exclusive CPU.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import json
import os
from pathlib import Path
from threading import Lock
from time import perf_counter
import warnings

_CAPTURE = ContextVar('hero_timing_capture',default=None)
_WRITE_LOCK = Lock()
_FAILED_PATHS = set()
MAX_CAPTURE_RECORDS = 100000


def profiling_enabled():
    """Cheap guard for high-frequency native render callbacks."""
    return _CAPTURE.get() is not None or bool(os.environ.get('HERO_PROFILE'))


def _write(path,record):
    try:
        # No implicit directory creation or fallback destination. Timing failure
        # must not fail a modeling transaction or disclose records elsewhere.
        with _WRITE_LOCK, Path(path).expanduser().open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n')
    except (OSError,ValueError) as error:
        if path not in _FAILED_PATHS:
            _FAILED_PATHS.add(path)
            warnings.warn(f'Could not write local HERO_PROFILE timings: {error}',RuntimeWarning,stacklevel=3)


@contextmanager
def capture_timings():
    """Collect bounded in-memory records for a local benchmark/test context."""
    records = []
    token = _CAPTURE.set(records)
    try:
        yield records
    finally:
        _CAPTURE.reset(token)


@contextmanager
def timing(phase,**labels):
    records = _CAPTURE.get()
    path = os.environ.get('HERO_PROFILE')
    if records is None and not path:
        yield
        return
    if not isinstance(phase,str) or not phase:
        raise ValueError('Timing phase must be a nonempty string')
    start = perf_counter()
    outcome = 'ok'
    try:
        yield
    except BaseException:
        outcome = 'error'
        raise
    finally:
        record = {'phase':phase,'elapsed_ms':(perf_counter()-start)*1000,'outcome':outcome}
        # Scalar labels are deliberately bounded. Arbitrary object reprs could
        # include document content or expensive geometry representations.
        record.update({k:v for k,v in labels.items() if isinstance(k,str) and k not in record
                       and (v is None or type(v) in (str,bool,int,float))})
        if records is not None and len(records)<MAX_CAPTURE_RECORDS:
            records.append(record)
        if path:
            _write(path,record)


def timed(phase):
    """Wrap a synchronous function with an optional inclusive timing span."""
    def decorate(function):
        @wraps(function)
        def measured(*args,**kwargs):
            if _CAPTURE.get() is None and not os.environ.get('HERO_PROFILE'):
                return function(*args,**kwargs)
            with timing(phase):
                return function(*args,**kwargs)
        return measured
    return decorate

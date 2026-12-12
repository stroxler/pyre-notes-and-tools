from typing import TypeVar

from endpoints import Reader, Recorder
from signals import record, sample

T = TypeVar("T")


def carry(value: T) -> T:
    return value


def sink_in_method() -> None:
    recorder = carry(Recorder())
    recorder.publish(sample())  # Pysa reports the flow here.


def source_in_method() -> None:
    reader = carry(Reader())
    record(reader.read())

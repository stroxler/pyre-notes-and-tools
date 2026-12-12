from typing import TypeVar

from channels import Drop, PassThrough, relay
from signals import record, sample

T = TypeVar("T")


def carry(value: T) -> T:
    return value


def local_relay(text: str) -> str:
    return text


def direct() -> None:
    record(sample())  # oracle: + direct


def no_source() -> None:
    record("constant")  # oracle: - no-source


def same_file() -> None:
    record(local_relay(sample()))  # oracle: + same-file


def cross_file() -> None:
    record(relay(sample()))  # oracle: + cross-file


def method_pass(channel: PassThrough) -> None:
    record(channel.relay(sample()))  # oracle: + typed-pass


def method_drop(channel: Drop) -> None:
    record(channel.relay(sample()))  # oracle: - typed-drop


def inferred_pass() -> None:
    channel = carry(PassThrough())
    record(channel.relay(sample()))  # oracle: + inferred-pass


def inferred_drop() -> None:
    channel = carry(Drop())
    record(channel.relay(sample()))  # oracle: - inferred-drop

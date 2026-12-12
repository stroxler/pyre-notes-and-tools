import markers
from relay import forward


def positive() -> None:
    text = markers.sample()
    alias = text
    markers.record(alias)


def negative() -> None:
    markers.record("constant")


def cross_file() -> None:
    forward(markers.sample())

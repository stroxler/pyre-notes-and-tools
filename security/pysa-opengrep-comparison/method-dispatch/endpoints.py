from signals import record, sample


class Recorder:
    def publish(self, value: str) -> None:
        record(value)


class Reader:
    def read(self) -> str:
        return sample()

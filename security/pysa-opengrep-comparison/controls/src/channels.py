class PassThrough:
    def relay(self, text: str) -> str:
        return text


class Drop:
    def relay(self, text: str) -> str:
        return "constant"


def relay(text: str) -> str:
    return text

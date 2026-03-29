from asyncio import AbstractEventLoop

_loop: AbstractEventLoop | None = None

def set_loop(loop: AbstractEventLoop) -> None:
    global _loop
    _loop = loop

def get_loop() -> AbstractEventLoop | None:
    return _loop
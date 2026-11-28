"""One physical Bluetooth owner across all copies of the emulator (Linux port).

Windows 原版使用 msvcrt 文件锁；Linux 使用 fcntl.flock 实现同样的互斥语义。
"""
import fcntl
from pathlib import Path
import tempfile


class RadioBusy(RuntimeError):
    pass


class RadioGuard:
    def __enter__(self):
        folder = Path(tempfile.gettempdir()) / 'xiaomi-q66-radio'
        folder.mkdir(exist_ok=True)
        self.stream = (folder / 'radio.lock').open('a+b')
        try:
            fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.stream.close()
            raise RadioBusy('已有模拟器占用电脑蓝牙，请先关闭原工程或其他文件夹中的模拟器。') from exc
        return self

    def __exit__(self, exc_type, exc, traceback):
        fcntl.flock(self.stream.fileno(), fcntl.LOCK_UN)
        self.stream.close()

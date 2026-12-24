"""Lớp tiếng tính theo khối cho bước trộn Long: đỉnh RAM không tăng theo số lớp (24/12/2026).

Trước đây mỗi lớp là một mảng cả bài (float64 stereo 70 phút = 3,2 GB), Long 45 phút cần ~12 GB. Nay mỗi lớp là một
`Layer`: cắt lát `[a:b]` mới tính hoặc đọc đúng đoạn đó. Lớp nào phải biết cả bài trước khi đặt mức (đo LUFS, đỉnh)
thì nằm trong file tạm (`Store`, `WavLayer`) và được đọc lại theo khối. File tạm đã gỡ tên ngay khi mở, tiến trình
chết giữa chừng cũng không để lại rác.
"""
from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
BLOCK = 20 * SR        # bội số của bước 10 ms (đường bao) và 50 ms (RMS nhạc), nên chia khối không đổi kết quả


def spans(n: int, block: int | None = None) -> Iterator[tuple[int, int]]:
    block = block or BLOCK
    for a in range(0, n, block):
        yield a, min(n, a + block)


class Layer:
    """Mảng chỉ đọc (n,) hoặc (n, 2) tính lười: `fn(a, b)` trả mẫu [a, b). Cắt lát như numpy theo trục thời gian."""

    def __init__(self, shape: tuple[int, ...], fn: Callable[[int, int], np.ndarray] | None = None):
        self.shape = shape
        self._fn = fn

    def _read(self, a: int, b: int) -> np.ndarray:
        return self._fn(a, b)

    def __len__(self) -> int:
        return self.shape[0]

    @property
    def ndim(self) -> int:
        return len(self.shape)

    def __getitem__(self, key):
        key, rest = (key[0], key[1:]) if isinstance(key, tuple) else (key, ())
        if isinstance(key, slice):
            a, b, step = key.indices(len(self))
            if step < 0:
                raise ValueError("Layer không cắt lát ngược (bước âm)")
            x = self._read(a, max(a, b))
            return x[(slice(None, None, step), *rest)]
        i = range(len(self))[key]
        return self._read(i, i + 1)[(0, *rest)]

    def __array__(self, dtype=None, copy=None):
        x = self[:]
        return x if dtype is None else x.astype(dtype, copy=False)


class Store(Layer):
    """Bộ đệm float32 trong file tạm thưa, khởi đầu toàn 0: cộng dồn ở vị trí bất kỳ, chỉ tốn đĩa ở chỗ đã ghi."""

    def __init__(self, *shape: int):
        super().__init__(shape)
        self._f = tempfile.TemporaryFile(prefix="mix_")
        self._frame = 4 * int(np.prod(shape[1:], dtype=int))
        self._f.truncate(shape[0] * self._frame)

    def _read(self, a: int, b: int) -> np.ndarray:
        x = np.empty((b - a, *self.shape[1:]), dtype="float32")
        if x.size:
            self._f.seek(a * self._frame)
            if self._f.readinto(memoryview(x).cast("B")) != x.nbytes:
                raise OSError("bộ đệm trộn tiếng: đọc thiếu dữ liệu")
        return x

    def add(self, i: int, x: np.ndarray) -> None:
        """Cộng `x` từ mẫu `i`; phần trước đầu bài (`i` âm) hoặc vượt cuối bài bị cắt."""
        if i < 0:
            x, i = x[-i:], 0
        x = x[: max(0, len(self) - i)]
        if len(x):
            cur = self._read(i, i + len(x))
            cur += x
            self._f.seek(i * self._frame)
            self._f.write(memoryview(cur).cast("B"))


class WavLayer(Layer):
    """Đọc theo khối từ một file wav stereo, nhân `gain`. Quá cuối file là lặng (độ dài `n` do người gọi đặt)."""

    def __init__(self, path: Path, n: int | None = None, start: int = 0, gain: float = 1.0):
        self._f = sf.SoundFile(path)
        super().__init__((self._f.frames if n is None else n, self._f.channels))
        self.start, self.gain = start, gain

    def cut(self, start: int, n: int, gain: float) -> None:
        self.start, self.gain, self.shape = start, gain, (n, self.shape[1])

    def _read(self, a: int, b: int) -> np.ndarray:
        x = np.zeros((b - a, self.shape[1]), dtype="float32")
        if (i := self.start + a) < self._f.frames:
            self._f.seek(i)
            self._f.read(out=x[: self._f.frames - i])
        if self.gain != 1.0:
            x *= self.gain
        return x


def peak(x) -> float:
    return max((float(np.abs(x[a:b]).max()) for a, b in spans(len(x))), default=0.0)


def write_wav(path: Path, x, subtype: str) -> None:
    with sf.SoundFile(path, "w", SR, 1 if x.ndim == 1 else x.shape[1], subtype) as f:
        for a, b in spans(len(x)):
            f.write(x[a:b])

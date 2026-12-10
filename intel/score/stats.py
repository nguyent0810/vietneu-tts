"""Kiểm định thống kê tất định, chỉ stdlib, cho gói agent (#642, ticket 181).

- `fisher_greater`  Fisher chính xác một phía (giàu lên) qua phân phối siêu bội.
- `bh`              Benjamini–Hochberg: p -> q (giữ thứ tự đầu vào).
- `wilson`          khoảng Wilson cho một tỉ lệ.
- `mann_whitney`    Mann–Whitney U hai phía, xấp xỉ chuẩn có hiệu chỉnh hạng trùng và hiệu chỉnh liên tục.
"""
from __future__ import annotations

import math
from statistics import NormalDist

_NORMAL = NormalDist()


def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def fisher_greater(k: int, n_marked: int, n_draw: int, n_total: int) -> float:
    """P(X >= k), X ~ siêu bội: rút `n_draw` (nhóm thắng) từ `n_total` video, trong đó `n_marked` video có đặc trưng.
    Đây là p một phía của Fisher cho bảng 2×2 (đặc trưng × thắng), giả thuyết đối: đặc trưng giàu lên ở nhóm thắng."""
    if not (0 <= n_marked <= n_total and 0 <= n_draw <= n_total):
        raise ValueError("tham số siêu bội sai")
    low, high = max(0, n_draw + n_marked - n_total), min(n_draw, n_marked)
    if k <= low:
        return 1.0
    if k > high:
        return 0.0
    denom = _log_comb(n_total, n_draw)
    terms = [_log_comb(n_marked, i) + _log_comb(n_total - n_marked, n_draw - i) - denom for i in range(k, high + 1)]
    top = max(terms)
    return min(1.0, math.exp(top) * sum(math.exp(t - top) for t in terms))


def bh(pvalues: list[float]) -> list[float]:
    """q-value Benjamini–Hochberg (FDR), cùng thứ tự với `pvalues`."""
    m = len(pvalues)
    if not m:
        return []
    order = sorted(range(m), key=lambda i: (pvalues[i], i))
    q = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, pvalues[i] * m / rank)
        q[i] = min(1.0, running)
    return q


def wilson(k: int, n: int, level: float = 0.90) -> tuple[float, float]:
    """Khoảng Wilson mức `level` cho tỉ lệ k/n; n = 0 -> (0, 1)."""
    if n <= 0:
        return 0.0, 1.0
    z = _NORMAL.inv_cdf(0.5 + level / 2)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def ranks(values: list[float]) -> list[float]:
    """Hạng trung bình (1-based), hạng trùng lấy trung bình."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    pos = 0
    while pos < len(order):
        end = pos
        while end + 1 < len(order) and values[order[end + 1]] == values[order[pos]]:
            end += 1
        rank = (pos + end) / 2 + 1
        for j in range(pos, end + 1):
            out[order[j]] = rank
        pos = end + 1
    return out


def mann_whitney(a: list[float], b: list[float]) -> float:
    """p hai phía của Mann–Whitney U (xấp xỉ chuẩn, hiệu chỉnh hạng trùng + liên tục). Nhóm rỗng hoặc mọi giá trị bằng nhau -> 1."""
    n1, n2 = len(a), len(b)
    if not n1 or not n2:
        return 1.0
    allv = list(a) + list(b)
    r = ranks(allv)
    u1 = sum(r[:n1]) - n1 * (n1 + 1) / 2
    n = n1 + n2
    counts: dict[float, int] = {}
    for value in allv:
        counts[value] = counts.get(value, 0) + 1
    tie = sum(t ** 3 - t for t in counts.values())
    var = n1 * n2 / 12 * ((n + 1) - tie / (n * (n - 1)))
    if var <= 0:
        return 1.0
    diff = abs(u1 - n1 * n2 / 2) - 0.5
    if diff <= 0:
        return 1.0
    return min(1.0, math.erfc(diff / math.sqrt(2 * var)))      # = 2(1 − Φ(z)) nhưng không tụt về 0 khi z lớn


def rank_shift(a: list[float], b: list[float]) -> int:
    """Hướng chênh hạng của `a` so với `b`: +1 nếu U(a) > n1·n2/2 (a hay lớn hơn), −1 nếu nhỏ hơn, 0 nếu cân."""
    if not a or not b:
        return 0
    r = ranks(list(a) + list(b))
    u1 = sum(r[:len(a)]) - len(a) * (len(a) + 1) / 2
    centre = len(a) * len(b) / 2
    return (u1 > centre) - (u1 < centre)

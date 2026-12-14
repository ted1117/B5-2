"""직접 구현한 정렬 알고리즘(병합 정렬).

표준 정렬 API를 쓰지 않는다. 원본을 건드리지 않고 새 리스트를 돌려주며,
`key` 함수가 돌려주는 값으로 원소를 비교한다.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def merge_sort(items: list, key: Callable[[Any], Any]) -> list:
    """병합 정렬. 반으로 나눠 각각 정렬한 뒤 합친다.

    key: 원소 하나를 받아 비교에 쓸 값을 돌려주는 함수 (예: `lambda c: c.timestamp`)
    시간 O(n log n)(평균/최악 동일), 추가 공간 O(n), 안정 정렬.
    """
    if len(items) < 2:
        return list(items)
    middle = len(items) // 2
    left = merge_sort(items[:middle], key)
    right = merge_sort(items[middle:], key)
    return _merge(left, right, key)


def _merge(left: list, right: list, key: Callable[[Any], Any]) -> list:
    """정렬된 두 리스트를 정렬된 하나로 합친다. O(len(left) + len(right))."""
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged

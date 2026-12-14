"""직접 구현한 정렬 알고리즘(병합 정렬).

표준 정렬 API를 쓰지 않는다. 원본을 건드리지 않고 새 리스트를 돌려주며,
`key` 함수가 돌려주는 값으로 원소를 비교한다.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def merge_sort(items: list, key: Callable[[Any], Any]) -> list:
    """병합 정렬로 오름차순 정렬한다.

    Args:
        items: 정렬할 리스트. 원본은 바뀌지 않는다.
        key: 원소를 받아 비교할 값을 돌려주는 함수(예: `lambda c: c.timestamp`).

    Returns:
        정렬된 새 리스트.
    """
    if len(items) < 2:
        return list(items)
    middle = len(items) // 2
    left = merge_sort(items[:middle], key)
    right = merge_sort(items[middle:], key)
    return _merge(left, right, key)


def _merge(left: list, right: list, key: Callable[[Any], Any]) -> list:
    """정렬된 두 리스트를 안정성을 지키며 하나로 합친다."""
    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        # 값이 같으면 왼쪽을 먼저 꺼내야 원래 순서가 유지된다(안정 정렬)
        if key(left[i]) <= key(right[j]):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged

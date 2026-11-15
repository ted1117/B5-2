"""직접 구현한 정렬 알고리즘(병합 정렬).

표준 정렬 API를 쓰지 않는다. 원본을 건드리지 않고 새 리스트를 돌려주며,
`key` 함수로 비교 기준을 바꿀 수 있다.
"""

from __future__ import annotations

from typing import Any, Callable

KeyFunc = Callable[[Any], Any]


def _identity(value: Any) -> Any:
    return value


def merge_sort(items: list, key: KeyFunc | None = None) -> list:
    """병합 정렬. 반으로 나눠 각각 정렬한 뒤 합친다.

    시간 O(n log n)(평균/최악 동일), 추가 공간 O(n), 안정 정렬.
    """
    key = key or _identity
    if len(items) < 2:
        return list(items)
    middle = len(items) // 2
    left = merge_sort(items[:middle], key)
    right = merge_sort(items[middle:], key)

    merged = []
    i = j = 0
    while i < len(left) and j < len(right):
        # 오른쪽이 "엄격히" 작을 때만 먼저 꺼낸다 -> 같은 값이면 왼쪽(원래 앞쪽)이 먼저: 안정성
        if key(right[j]) < key(left[i]):
            merged.append(right[j])
            j += 1
        else:
            merged.append(left[i])
            i += 1
    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged

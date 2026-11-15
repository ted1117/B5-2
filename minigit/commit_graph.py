"""커밋 그래프(DAG)와 그래프 탐색 알고리즘.

- 저장: hash -> Commit 해시맵 (평균 O(1) 조회)
- 간선: 자식 -> 부모(parents). 탐색 편의를 위해 부모 -> 자식(children)도 함께 보관한다.
- DAG 보장: 커밋은 불변이고, 새 커밋은 "이미 존재하는" 커밋만 부모로 가질 수 있다.
  따라서 나중에 만들어진 커밋에서 이전 커밋으로만 간선이 생기고, 사이클이 만들어질 수 없다.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .errors import MiniGitError

HASH_LENGTH = 7


@dataclass(frozen=True)
class Commit:
    """커밋 노드. 생성 후에는 바뀌지 않는다(불변)."""

    hash: str
    message: str
    author: str
    timestamp: float
    parents: tuple[str, ...]
    branch: str = ""  # 커밋이 만들어진 브랜치 (로그 표시용)
    seq: int = 0  # 생성 순번 (1부터 시작)


class CommitGraph:
    """커밋들을 담는 방향성 비순환 그래프."""

    def __init__(self) -> None:
        self._commits: dict[str, Commit] = {}  # 삽입 순서 = 생성 순서
        self._children: dict[str, list[str]] = {}

    # ------------------------------------------------------------------ 저장/조회

    def __len__(self) -> int:
        return len(self._commits)

    def __contains__(self, commit_hash: str) -> bool:
        return commit_hash in self._commits

    def get(self, commit_hash: str) -> Commit:
        """hash로 커밋을 찾는다. 없으면 `Unknown commit` 오류."""
        commit = self._commits.get(commit_hash)
        if commit is None:
            raise MiniGitError(f"Unknown commit: {commit_hash}")
        return commit

    def all_commits(self) -> list[Commit]:
        """생성 순서대로 모든 커밋을 돌려준다."""
        return list(self._commits.values())

    def add_commit(
        self,
        message: str,
        author: str,
        timestamp: float,
        parents: tuple[str, ...] | list[str] = (),
        branch: str = "",
    ) -> Commit:
        """새 커밋을 그래프에 추가한다. 부모는 모두 이미 존재해야 한다."""
        unique_parents: list[str] = []
        for parent in parents:
            if parent not in self._commits:
                raise MiniGitError(f"Unknown commit: {parent}")
            if parent not in unique_parents:
                unique_parents.append(parent)

        seq = len(self._commits) + 1
        commit = Commit(
            hash=self._new_hash(seq, message, author, timestamp, unique_parents),
            message=message,
            author=author,
            timestamp=timestamp,
            parents=tuple(unique_parents),
            branch=branch,
            seq=seq,
        )
        self._commits[commit.hash] = commit
        self._children[commit.hash] = []
        for parent in unique_parents:
            self._children[parent].append(commit.hash)
        return commit

    def _new_hash(
        self, seq: int, message: str, author: str, timestamp: float, parents: list[str]
    ) -> str:
        """커밋 내용 + 순번으로 SHA-1을 만들고 앞 7자리를 쓴다.

        7자리로 자르면 충돌할 수 있으므로, 이미 쓰인 hash면 nonce를 올려 다시 뽑는다.
        저장소에 없는 값이 나올 때까지 반복하므로 세션 내 유일성이 보장된다.
        """
        nonce = 0
        while True:
            raw = f"{seq}|{nonce}|{author}|{timestamp}|{message}|{','.join(parents)}"
            candidate = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:HASH_LENGTH]
            if candidate not in self._commits:
                return candidate
            nonce += 1

    # ------------------------------------------------------------------ 알고리즘

    def topological_order(self) -> list[Commit]:
        """부모가 항상 자식보다 먼저 나오는 순서(위상 정렬, Kahn 알고리즘).

        진입 차수(= 아직 출력되지 않은 부모 수)가 0인 커밋부터 큐에 넣고,
        커밋을 하나 꺼낼 때마다 자식들의 진입 차수를 1씩 줄인다. O(V + E).
        """
        remaining_parents = {h: len(c.parents) for h, c in self._commits.items()}
        queue = [h for h, count in remaining_parents.items() if count == 0]
        order: list[Commit] = []
        front = 0  # list를 큐처럼 쓰기 위한 읽기 위치
        while front < len(queue):
            current = queue[front]
            front += 1
            order.append(self._commits[current])
            for child in self._children[current]:
                remaining_parents[child] -= 1
                if remaining_parents[child] == 0:
                    queue.append(child)
        return order

    def ancestors(self, commit_hash: str) -> list[str]:
        """부모 방향으로 도달 가능한 모든 조상 hash (자기 자신 제외, 가까운 순, BFS).

        부모가 여럿인 커밋이 있으면 같은 조상을 여러 경로로 만나므로,
        visited 집합으로 한 번만 담는다. O(V + E).
        """
        start = self.get(commit_hash)
        visited = {start.hash}
        queue = [start.hash]
        result: list[str] = []
        front = 0
        while front < len(queue):
            current = queue[front]
            front += 1
            for parent in self._commits[current].parents:
                if parent not in visited:
                    visited.add(parent)
                    result.append(parent)
                    queue.append(parent)
        return result

    def shortest_path(self, start_hash: str, goal_hash: str) -> list[str] | None:
        """커밋-부모 연결을 무방향 간선으로 본 최단 경로. 없으면 None.

        1) goal에서 BFS를 돌려 각 커밋의 "goal까지 거리"를 구한다.
        2) start에서 출발해, 거리가 정확히 1 줄어드는 이웃 중 hash가 가장 작은 쪽으로 간다.
        매 단계에서 가장 작은 hash를 고르므로, 최단 경로가 여러 개일 때
        `h1->h2->...` 문자열의 사전순이 가장 작은 경로가 된다(hash 길이가 모두 같다).
        """
        start = self.get(start_hash).hash
        goal = self.get(goal_hash).hash

        distance = {goal: 0}
        queue = [goal]
        front = 0
        while front < len(queue):
            current = queue[front]
            front += 1
            if current == start:
                break  # start보다 goal에 가까운 커밋은 이미 모두 거리가 매겨졌다
            for neighbor in self._neighbors(current):
                if neighbor not in distance:
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)

        if start not in distance:
            return None

        path = [start]
        current = start
        while current != goal:
            best = None
            for neighbor in self._neighbors(current):
                if distance.get(neighbor) == distance[current] - 1:
                    if best is None or neighbor < best:
                        best = neighbor
            current = best
            path.append(current)
        return path

    def _neighbors(self, commit_hash: str) -> list[str]:
        """무방향으로 봤을 때의 이웃: 부모 + 자식."""
        return list(self._commits[commit_hash].parents) + self._children[commit_hash]

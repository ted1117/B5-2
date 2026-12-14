"""커밋 그래프(DAG)와 그래프 탐색 알고리즘.

- 저장: hash -> Commit 해시맵 (평균 O(1) 조회)
- 간선: 자식 -> 부모(parents). 탐색 편의를 위해 부모 -> 자식(children)도 함께 보관한다.
- DAG 보장: 커밋은 불변이고, 새 커밋은 "이미 존재하는" 커밋만 부모로 가질 수 있다.
  따라서 나중에 만들어진 커밋에서 이전 커밋으로만 간선이 생기고, 사이클이 만들어질 수 없다.
"""

from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass

from minigit.errors import MiniGitError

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
        """hash로 커밋을 찾는다.

        Args:
            commit_hash: 찾을 커밋의 hash.

        Returns:
            hash에 해당하는 커밋.

        Raises:
            MiniGitError: commit_hash에 해당하는 커밋이 없을 때.
        """
        commit = self._commits.get(commit_hash)
        if commit is None:
            raise MiniGitError(f"Unknown commit: {commit_hash}")
        return commit

    def all_commits(self) -> list[Commit]:
        """모든 커밋을 생성 순서대로 돌려준다."""
        return list(self._commits.values())

    def add_commit(
        self,
        message: str,
        author: str,
        timestamp: float,
        parents: tuple[str, ...] | list[str] = (),
        branch: str = "",
    ) -> Commit:
        """새 커밋을 만들어 그래프에 추가한다.

        Args:
            message: 커밋 메시지.
            author: 작성자 이름.
            timestamp: 커밋 시각(유닉스 시간, 초).
            parents: 부모 커밋의 hash들. 중복된 값은 한 번만 남긴다.
            branch: 커밋이 만들어진 브랜치 이름(로그 표시용).

        Returns:
            추가된 커밋.

        Raises:
            MiniGitError: parents 중 그래프에 없는 커밋이 있을 때.
        """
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
        """커밋 내용과 순번의 SHA-1 앞 7자리로 유일한 hash를 만든다."""
        nonce = 0
        while True:
            raw = f"{seq}|{nonce}|{author}|{timestamp}|{message}|{','.join(parents)}"
            candidate = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:HASH_LENGTH]
            if candidate not in self._commits:
                return candidate
            # 7자리로 자르면 충돌할 수 있어, 쓰이지 않은 hash가 나올 때까지 다시 만든다
            nonce += 1

    # ------------------------------------------------------------------ 알고리즘

    def topological_order(self) -> list[Commit]:
        """모든 커밋을 부모가 자식보다 먼저 나오는 순서로 정렬한다.

        Returns:
            위상 정렬된 커밋 목록.
        """
        # 아직 출력되지 않은 부모 수(진입 차수). 0이 되어야 큐에 들어간다
        remaining_parents = {h: len(c.parents) for h, c in self._commits.items()}
        queue = deque(h for h, count in remaining_parents.items() if count == 0)
        order: list[Commit] = []
        while queue:
            current = queue.popleft()
            order.append(self._commits[current])
            for child in self._children[current]:
                remaining_parents[child] -= 1
                if remaining_parents[child] == 0:
                    queue.append(child)
        return order

    def ancestors(self, commit_hash: str) -> list[str]:
        """커밋의 모든 조상을 가까운 순으로 찾는다.

        Args:
            commit_hash: 조상을 찾을 커밋의 hash.

        Returns:
            조상 hash 목록. 자기 자신은 포함하지 않는다.

        Raises:
            MiniGitError: commit_hash에 해당하는 커밋이 없을 때.
        """
        start = self.get(commit_hash)
        visited = {start.hash}
        queue = deque([start.hash])
        result: list[str] = []
        while queue:
            current = queue.popleft()
            for parent in self._commits[current].parents:
                # 부모가 여럿이면 같은 조상을 여러 경로로 만나므로 한 번만 담는다
                if parent not in visited:
                    visited.add(parent)
                    result.append(parent)
                    queue.append(parent)
        return result

    def shortest_path(self, start_hash: str, goal_hash: str) -> list[str] | None:
        """두 커밋 사이의 최단 경로를 찾는다.

        최단 경로가 여러 개면 사전순으로 가장 작은 경로를 고른다.

        Args:
            start_hash: 출발 커밋의 hash.
            goal_hash: 도착 커밋의 hash.

        Returns:
            출발과 도착을 포함한 hash 목록. 경로가 없으면 None.

        Raises:
            MiniGitError: 두 커밋 중 하나라도 없을 때.
        """
        start = self.get(start_hash).hash
        goal = self.get(goal_hash).hash

        # 1단계: goal에서 BFS를 돌려 각 커밋의 "goal까지 거리"를 구한다
        distance = {goal: 0}
        queue = deque([goal])
        while queue:
            current = queue.popleft()
            if current == start:
                break  # start보다 goal에 가까운 커밋은 이미 모두 거리가 매겨졌다
            for neighbor in self._neighbors(current):
                if neighbor not in distance:
                    distance[neighbor] = distance[current] + 1
                    queue.append(neighbor)

        if start not in distance:
            return None

        # 2단계: start에서 거리가 1 줄어드는 이웃 중 가장 작은 hash로 이동한다.
        # hash 길이가 모두 같아, 매번 가장 작은 hash를 고르면 전체 경로도 사전순 최소가 된다
        path = [start]
        current = start
        while current != goal:
            step = distance[current] - 1
            current = min(
                neighbor
                for neighbor in self._neighbors(current)
                if distance.get(neighbor) == step
            )
            path.append(current)
        return path

    def _neighbors(self, commit_hash: str) -> list[str]:
        """무방향으로 본 이웃(부모와 자식)의 hash 목록을 돌려준다."""
        return list(self._commits[commit_hash].parents) + self._children[commit_hash]

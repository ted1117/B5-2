"""저장소 상태(브랜치, HEAD, 현재 사용자)와 명령별 동작."""

from __future__ import annotations

import time
from collections.abc import Callable

from minigit.commit_graph import Commit, CommitGraph
from minigit.errors import MiniGitError
from minigit.index import InvertedIndex
from minigit.sorting import merge_sort

DEFAULT_BRANCH = "main"
SORT_KEYS = {
    "date": lambda commit: commit.timestamp,
    "author": lambda commit: commit.author.lower(),
}


class Repository:
    """메모리 위에서만 동작하는 Mini Git 저장소.

    - branches: 브랜치 이름 -> 그 브랜치의 최신 커밋 hash (커밋이 없으면 None)
    - head: 현재 브랜치 이름
    """

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self.graph = CommitGraph()
        self.index = InvertedIndex()
        self.branches: dict[str, str | None] = {}
        self.head: str | None = None
        self.user: str | None = None

    @property
    def initialized(self) -> bool:
        return self.head is not None

    @property
    def head_commit(self) -> str | None:
        """현재 브랜치가 가리키는 커밋 hash."""
        return self.branches[self.head] if self.initialized else None

    def _require_init(self) -> None:
        if not self.initialized:
            raise MiniGitError("Not initialized. Run: INIT <user_name>")

    # ------------------------------------------------------------------ 저장소/브랜치

    def init(self, user: str) -> bool:
        """저장소를 초기화하고 현재 사용자를 정한다.

        이미 초기화된 저장소라면 이력은 그대로 두고 현재 사용자만 바꾼다
        (여러 작성자의 커밋을 만들 수 있게 하기 위함). 새로 만들었으면 True.
        """
        self.user = user
        if self.initialized:
            return False
        self.branches = {DEFAULT_BRANCH: None}
        self.head = DEFAULT_BRANCH
        return True

    def create_branch(self, name: str) -> None:
        """현재 커밋(HEAD)을 가리키는 새 브랜치를 만든다."""
        self._require_init()
        if name in self.branches:
            raise MiniGitError(f"Branch already exists: {name}")
        self.branches[name] = self.head_commit

    def switch(self, name: str) -> bool:
        """HEAD를 다른 브랜치로 옮긴다. 이미 그 브랜치였으면 False."""
        self._require_init()
        if name not in self.branches:
            raise MiniGitError(f"Unknown branch: {name}")
        if name == self.head:
            return False
        self.head = name
        return True

    def commit(self, message: str) -> Commit:
        """현재 HEAD를 부모로 하는 새 커밋을 만든다.

        커밋을 그래프에 넣고, 역색인을 갱신하고, 현재 브랜치를 전진시킨다.
        """
        self._require_init()
        parent = self.head_commit
        commit = self.graph.add_commit(
            message=message,
            author=self.user,
            timestamp=self._clock(),
            parents=(parent,) if parent else (),
            branch=self.head,
        )
        self.index.add(commit)
        self.branches[self.head] = commit.hash
        return commit

    # ------------------------------------------------------------------ 로그/탐색/검색

    def log(self, sort_by: str | None = None) -> list[Commit]:
        """커밋 목록. 기본은 부모가 먼저 나오는 위상 정렬 순서.

        sort_by가 "date"/"author"면 그 기준으로 오름차순 정렬한다. 안정 정렬(병합 정렬)이라
        값이 같은 커밋끼리는 위상 정렬 순서가 유지된다.
        """
        self._require_init()
        commits = self.graph.topological_order()
        if sort_by is None:
            return commits
        if sort_by not in SORT_KEYS:
            raise MiniGitError("Invalid args")
        return merge_sort(commits, key=SORT_KEYS[sort_by])

    def path(self, start: str, goal: str) -> list[str] | None:
        """두 커밋 사이의 최단 경로(hash 목록). 없으면 None."""
        self._require_init()
        return self.graph.shortest_path(start, goal)

    def ancestors(self, commit_hash: str) -> list[Commit]:
        """해당 커밋의 모든 조상 커밋(가까운 순)."""
        self._require_init()
        return [self.graph.get(h) for h in self.graph.ancestors(commit_hash)]

    def search(self, keyword: str) -> list[Commit]:
        """메시지에 키워드가 들어 있는 커밋들(역색인 기반)."""
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_keyword(keyword)]

    def search_author(self, author: str) -> list[Commit]:
        """특정 작성자의 커밋들(역색인 기반)."""
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_author(author)]

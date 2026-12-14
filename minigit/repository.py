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
        """저장소가 초기화되었는지 여부."""
        return self.head is not None

    @property
    def head_commit(self) -> str | None:
        """현재 브랜치가 가리키는 커밋 hash. 커밋이 없으면 None."""
        return self.branches[self.head] if self.initialized else None

    def _require_init(self) -> None:
        """저장소가 초기화되지 않았으면 MiniGitError를 낸다."""
        if not self.initialized:
            raise MiniGitError("Not initialized. Run: INIT <user_name>")

    # ------------------------------------------------------------------ 저장소/브랜치

    def init(self, user: str) -> bool:
        """저장소를 초기화하고 현재 사용자를 정한다.

        이미 초기화된 저장소라면 이력은 그대로 두고 현재 사용자만 바꾼다.

        Args:
            user: 현재 사용자 이름. 이후 커밋의 작성자가 된다.

        Returns:
            새로 초기화했으면 True, 이미 초기화되어 있었으면 False.
        """
        # 여러 작성자의 커밋을 만들 수 있도록, 다시 실행하면 사용자만 바꾼다
        self.user = user
        if self.initialized:
            return False
        self.branches = {DEFAULT_BRANCH: None}
        self.head = DEFAULT_BRANCH
        return True

    def create_branch(self, name: str) -> None:
        """현재 커밋(HEAD)을 가리키는 새 브랜치를 만든다.

        Args:
            name: 새 브랜치 이름.

        Raises:
            MiniGitError: 초기화되지 않았거나 같은 이름의 브랜치가 있을 때.
        """
        self._require_init()
        if name in self.branches:
            raise MiniGitError(f"Branch already exists: {name}")
        self.branches[name] = self.head_commit

    def switch(self, name: str) -> bool:
        """HEAD를 다른 브랜치로 옮긴다.

        Args:
            name: 옮겨 갈 브랜치 이름.

        Returns:
            옮겼으면 True, 이미 그 브랜치였으면 False.

        Raises:
            MiniGitError: 초기화되지 않았거나 브랜치가 없을 때.
        """
        self._require_init()
        if name not in self.branches:
            raise MiniGitError(f"Unknown branch: {name}")
        if name == self.head:
            return False
        self.head = name
        return True

    def commit(self, message: str) -> Commit:
        """현재 HEAD를 부모로 하는 새 커밋을 만든다.

        역색인에 커밋을 등록하고 현재 브랜치를 새 커밋으로 옮긴다.

        Args:
            message: 커밋 메시지.

        Returns:
            만들어진 커밋.

        Raises:
            MiniGitError: 저장소가 초기화되지 않았을 때.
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
        """저장소의 모든 커밋을 순서대로 돌려준다.

        Args:
            sort_by: 정렬 기준("date" 또는 "author", 오름차순). None이면 위상 정렬 순서.

        Returns:
            커밋 목록. 정렬 기준 값이 같은 커밋끼리는 위상 정렬 순서를 유지한다.

        Raises:
            MiniGitError: 초기화되지 않았거나 지원하지 않는 정렬 기준일 때.
        """
        self._require_init()
        commits = self.graph.topological_order()
        if sort_by is None:
            return commits
        if sort_by not in SORT_KEYS:
            raise MiniGitError("Invalid args")
        # 안정 정렬이라 값이 같은 커밋끼리는 위상 정렬 순서가 유지된다
        return merge_sort(commits, key=SORT_KEYS[sort_by])

    def path(self, start: str, goal: str) -> list[str] | None:
        """두 커밋 사이의 최단 경로를 찾는다.

        Args:
            start: 출발 커밋의 hash.
            goal: 도착 커밋의 hash.

        Returns:
            출발과 도착을 포함한 hash 목록. 경로가 없으면 None.

        Raises:
            MiniGitError: 초기화되지 않았거나 커밋이 없을 때.
        """
        self._require_init()
        return self.graph.shortest_path(start, goal)

    def ancestors(self, commit_hash: str) -> list[Commit]:
        """커밋의 모든 조상을 가까운 순으로 찾는다.

        Args:
            commit_hash: 조상을 찾을 커밋의 hash.

        Returns:
            조상 커밋 목록. 자기 자신은 포함하지 않는다.

        Raises:
            MiniGitError: 초기화되지 않았거나 커밋이 없을 때.
        """
        self._require_init()
        return [self.graph.get(h) for h in self.graph.ancestors(commit_hash)]

    def search(self, keyword: str) -> list[Commit]:
        """키워드가 메시지에 들어 있는 커밋을 찾는다.

        Args:
            keyword: 검색어. 여러 단어면 모든 단어를 포함한 커밋만 찾는다(AND).

        Returns:
            커밋 목록(생성 순). 없으면 빈 목록.

        Raises:
            MiniGitError: 저장소가 초기화되지 않았을 때.
        """
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_keyword(keyword)]

    def search_author(self, author: str) -> list[Commit]:
        """작성자가 만든 커밋을 찾는다.

        Args:
            author: 작성자 이름. 대소문자까지 정확히 일치해야 한다.

        Returns:
            커밋 목록(생성 순). 없으면 빈 목록.

        Raises:
            MiniGitError: 저장소가 초기화되지 않았을 때.
        """
        self._require_init()
        return [self.graph.get(h) for h in self.index.search_author(author)]

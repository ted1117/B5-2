"""역색인(Inverted Index): keyword -> 커밋 hash 목록, author -> 커밋 hash 목록.

검색할 때 모든 커밋을 훑지 않고(O(N)), 해시맵에서 후보 목록을 바로 꺼낸다(평균 O(1) + 결과 수).
"""

from __future__ import annotations

from minigit.commit_graph import Commit

_PUNCTUATION = ".,!?;:()[]{}\"'`"


def tokenize_message(text: str) -> list[str]:
    """텍스트를 검색용 토큰으로 나눈다.

    공백으로 나눈 뒤 소문자로 바꾸고 양끝 문장부호를 뗀다("Bug." -> "bug").

    Args:
        text: 커밋 메시지 또는 검색어.

    Returns:
        토큰 목록. 문장부호뿐인 토큰은 그대로 남긴다.
    """
    tokens: list[str] = []
    for raw in text.split():
        lowered = raw.lower()
        tokens.append(lowered.strip(_PUNCTUATION) or lowered)
    return tokens


class InvertedIndex:
    """커밋 메시지 키워드와 작성자에 대한 역색인."""

    def __init__(self) -> None:
        self._by_keyword: dict[str, list[str]] = {}
        self._by_author: dict[str, list[str]] = {}

    def add(self, commit: Commit) -> None:
        """커밋을 키워드 색인과 작성자 색인에 등록한다.

        Args:
            commit: 등록할 커밋.
        """
        for token in tokenize_message(commit.message):
            posting = self._by_keyword.setdefault(token, [])
            # 같은 단어가 한 메시지에 여러 번 나와도 hash는 한 번만 넣는다
            if not posting or posting[-1] != commit.hash:
                posting.append(commit.hash)
        self._by_author.setdefault(commit.author, []).append(commit.hash)

    def search_keyword(self, query: str) -> list[str]:
        """키워드가 메시지에 들어 있는 커밋을 찾는다.

        Args:
            query: 검색어. 여러 단어면 모든 단어를 포함한 커밋만 찾는다(AND).

        Returns:
            커밋 hash 목록(생성 순). 없으면 빈 목록.
        """
        tokens = tokenize_message(query)
        if not tokens:
            return []
        result = list(self._by_keyword.get(tokens[0], []))
        for token in tokens[1:]:
            allowed = set(self._by_keyword.get(token, []))
            result = [commit_hash for commit_hash in result if commit_hash in allowed]
        return result

    def search_author(self, author: str) -> list[str]:
        """작성자가 만든 커밋을 찾는다.

        Args:
            author: 작성자 이름. 대소문자까지 정확히 일치해야 한다.

        Returns:
            커밋 hash 목록(생성 순). 없으면 빈 목록.
        """
        return list(self._by_author.get(author, []))

"""역색인(Inverted Index): keyword -> 커밋 hash 목록, author -> 커밋 hash 목록.

검색할 때 모든 커밋을 훑지 않고(O(N)), 해시맵에서 후보 목록을 바로 꺼낸다(평균 O(1) + 결과 수).
"""

from __future__ import annotations

from minigit.commit_graph import Commit

_PUNCTUATION = ".,!?;:()[]{}\"'`"


def tokenize_message(text: str) -> list[str]:
    """메시지를 공백으로 나누고 소문자로 정규화한 토큰 목록.

    토큰 양끝의 문장부호는 떼어 낸다("bug." -> "bug"). 문장부호뿐인 토큰은 그대로 둔다.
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
        """커밋 하나를 두 인덱스에 등록한다. 커밋 생성 시점에 호출된다."""
        for token in tokenize_message(commit.message):
            posting = self._by_keyword.setdefault(token, [])
            # 같은 단어가 한 메시지에 여러 번 나와도 hash는 한 번만 넣는다
            if not posting or posting[-1] != commit.hash:
                posting.append(commit.hash)
        self._by_author.setdefault(commit.author, []).append(commit.hash)

    def search_keyword(self, query: str) -> list[str]:
        """키워드를 포함한 커밋 hash 목록(생성 순).

        질의가 여러 단어면 모든 단어를 포함한 커밋만 돌려준다(AND).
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
        """해당 작성자의 커밋 hash 목록(생성 순). 이름은 정확히 일치해야 한다."""
        return list(self._by_author.get(author, []))

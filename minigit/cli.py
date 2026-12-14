"""REPL 기반 CLI: 명령 파싱 -> 실행 -> 결과 출력."""

from __future__ import annotations

import time

from minigit.commit_graph import Commit
from minigit.errors import MiniGitError
from minigit.repository import Repository

PROMPT = "mini-git> "
INVALID_ARGS = "Invalid args"

HELP_TEXT = """Commands (case-insensitive):
  INIT <user_name>              Initialize repository / set current user
  BRANCH <branch_name>          Create a branch at HEAD
  SWITCH <branch_name>          Move HEAD to a branch
  COMMIT <message>              Create a commit on the current branch
  LOG                           List commits, parents before children
  LOG --sort-by=date|author     List commits sorted by date or author
  PATH <commit1> <commit2>      Shortest path between two commits
  ANCESTORS <commit_hash>       All ancestors of a commit
  SEARCH <keyword>              Find commits by message keyword
  SEARCH --author=<name>        Find commits by author
  STATUS                        Show current branch, user and branches
  HELP                          Show this help
  EXIT | QUIT                   Leave Mini Git
Wrap arguments that contain spaces in quotes: COMMIT "Add login feature\""""


class MiniGitCLI:
    """명령 문자열을 받아 Repository를 조작하고 출력 문자열을 만든다."""

    def __init__(self, repo: Repository | None = None) -> None:
        self.repo = repo or Repository()
        self.running = True
        self._commands = {
            "init": self._init,
            "branch": self._branch,
            "switch": self._switch,
            "commit": self._commit,
            "log": self._log,
            "path": self._path,
            "ancestors": self._ancestors,
            "search": self._search,
            "status": self._status,
            "help": self._help,
            "exit": self._exit,
            "quit": self._exit,
        }

    # ------------------------------------------------------------------ REPL

    def run(self) -> None:
        """종료 명령이나 입력 끝(EOF)까지 명령을 반복해서 처리한다."""
        while self.running:
            try:
                line = input(PROMPT)
            except (EOFError, KeyboardInterrupt):
                print()
                break
            output = self.execute(line)
            if output:
                print(output)
                print()

    def execute(self, line: str) -> str:
        """명령 한 줄을 실행한다.

        Args:
            line: 사용자가 입력한 명령 한 줄.

        Returns:
            출력할 문자열. MiniGitError가 나면 그 오류 메시지를 돌려준다.
        """
        try:
            tokens = self._tokenize(line)
            if not tokens:
                return ""
            handler = self._commands.get(tokens[0].lower())
            if handler is None:
                return f"Unknown command: {tokens[0]}"
            return "\n".join(handler(tokens[1:]))
        except MiniGitError as error:
            return str(error)

    # ------------------------------------------------------------------ 파싱/인자 검사/출력 도우미

    @staticmethod
    def _tokenize(line: str) -> list[str]:
        """명령 한 줄을 따옴표를 고려해 토큰으로 나눈다."""
        # 예: `SEARCH --author="Alice Kim"` -> ["SEARCH", "--author=Alice Kim"]
        tokens: list[str] = []
        current: list[str] = []
        in_token = False
        quote = None
        for char in line:
            if quote:
                if char == quote:
                    quote = None
                else:
                    current.append(char)
            elif char in "\"'":
                quote = char
                in_token = True  # 빈 문자열 ""도 토큰으로 인정
            elif char.isspace():
                if in_token:
                    tokens.append("".join(current))
                    current = []
                    in_token = False
            else:
                current.append(char)
                in_token = True
        if quote:  # 따옴표가 닫히지 않았다
            raise MiniGitError(INVALID_ARGS)
        if in_token:
            tokens.append("".join(current))
        return tokens

    @staticmethod
    def _expect(args: list[str], count: int) -> None:
        """인자 개수가 맞고 빈 인자가 없는지 확인한다."""
        if len(args) != count or any(not arg.strip() for arg in args):
            raise MiniGitError(INVALID_ARGS)

    @staticmethod
    def _option_value(arg: str, option: str) -> str | None:
        """`--옵션=값` 형식의 인자에서 값을 꺼낸다. 형식이 다르면 None."""
        prefix = f"--{option}="
        # 옵션 이름은 대소문자를 구분하지 않는다
        if arg[: len(prefix)].lower() == prefix:
            return arg[len(prefix) :]
        return None

    @staticmethod
    def _format_timestamp(timestamp: float) -> str:
        """유닉스 시간을 `YYYY-MM-DD HH:MM:SS` 형식의 현지 시각으로 바꾼다."""
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))

    @classmethod
    def _format_commit(cls, commit: Commit) -> list[str]:
        """커밋 하나를 LOG 출력용 줄 목록으로 만든다."""
        header = (
            f"commit {commit.hash} ({commit.author}, "
            f"{cls._format_timestamp(commit.timestamp)}) [{commit.branch}]"
        )
        if commit.parents:
            header += " parents: " + ", ".join(commit.parents)
        return [header, commit.message]

    @staticmethod
    def _format_found(commits: list[Commit]) -> list[str]:
        """검색 결과를 출력용 줄 목록으로 만든다."""
        if not commits:
            return ["No commits found."]
        noun = "commit" if len(commits) == 1 else "commits"
        lines = [f"Found {len(commits)} {noun}:", ""]
        lines += [f"- {commit.hash}: {commit.message}" for commit in commits]
        return lines

    # ------------------------------------------------------------------ 명령 처리기

    def _init(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        created = self.repo.init(args[0])
        return [
            "Initialized repository." if created else "Repository already initialized.",
            f"Current branch: {self.repo.head}",
            f"Current user: {self.repo.user}",
        ]

    def _branch(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        self.repo.create_branch(args[0])
        return [f"Created branch: {args[0]}"]

    def _switch(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        if self.repo.switch(args[0]):
            return [f"Switched to branch: {args[0]}"]
        return [f"Already on branch: {args[0]}"]

    def _commit(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        commit = self.repo.commit(args[0])
        return [f"[{commit.branch} {commit.hash}] {commit.message}"]

    def _log(self, args: list[str]) -> list[str]:
        sort_by = None
        if args:
            self._expect(args, 1)
            sort_by = self._option_value(args[0], "sort-by")
            if sort_by is None:
                raise MiniGitError(INVALID_ARGS)
            sort_by = sort_by.lower()
        commits = self.repo.log(sort_by)
        if not commits:
            return ["No commits yet."]
        lines: list[str] = []
        for commit in commits:
            lines += self._format_commit(commit)
        return lines

    def _path(self, args: list[str]) -> list[str]:
        self._expect(args, 2)
        path = self.repo.path(args[0].lower(), args[1].lower())
        if path is None:
            return ["No path"]
        return ["Path: " + " -> ".join(path)]

    def _ancestors(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        commit_hash = args[0].lower()
        ancestors = self.repo.ancestors(commit_hash)
        if not ancestors:
            return ["No ancestors."]
        lines = [f"Ancestors of {commit_hash} ({len(ancestors)}):"]
        lines += [f"- {commit.hash}: {commit.message}" for commit in ancestors]
        return lines

    def _search(self, args: list[str]) -> list[str]:
        self._expect(args, 1)
        if args[0].startswith("--"):
            author = self._option_value(args[0], "author")
            if not author or not author.strip():
                raise MiniGitError(INVALID_ARGS)
            return self._format_found(self.repo.search_author(author))
        return self._format_found(self.repo.search(args[0]))

    def _status(self, args: list[str]) -> list[str]:
        self._expect(args, 0)
        repo = self.repo
        repo.log()  # 초기화 여부 확인
        lines = [
            f"On branch: {repo.head} (HEAD: {repo.head_commit or 'no commits'})",
            f"Current user: {repo.user}",
            f"Commits: {len(repo.graph)}",
            "Branches:",
        ]
        for name, tip in repo.branches.items():
            marker = "*" if name == repo.head else " "
            lines.append(f"{marker} {name} -> {tip or 'no commits'}")
        return lines

    def _help(self, args: list[str]) -> list[str]:
        return [HELP_TEXT]

    def _exit(self, args: list[str]) -> list[str]:
        self.running = False
        return ["Bye."]

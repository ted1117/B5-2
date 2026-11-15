"""Mini Git 전역에서 쓰는 예외."""


class MiniGitError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류. 메시지가 곧 CLI 출력이 된다."""

"""Mini Git 엔트리 포인트. 실행: python main.py"""

from minigit.cli import MiniGitCLI


def main() -> None:
    MiniGitCLI().run()


if __name__ == "__main__":
    main()

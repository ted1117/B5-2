"""Mini Git 동작 검증. 실행: python -m unittest discover -s tests"""

import unittest

from minigit.cli import MiniGitCLI, tokenize
from minigit.commit_graph import CommitGraph
from minigit.errors import MiniGitError
from minigit.repository import Repository
from minigit.sorting import merge_sort


class FakeClock:
    """호출할 때마다 60초씩 흐르는 시계."""

    def __init__(self):
        self.now = 1_700_000_000.0

    def __call__(self):
        self.now += 60
        return self.now


def make_cli():
    return MiniGitCLI(Repository(clock=FakeClock()))


def commit(cli, message):
    """커밋을 만들고 hash를 돌려준다. 출력 형식: [branch hash] message"""
    return cli.execute(f'commit "{message}"').split("]")[0].split()[1]


class TokenizeTest(unittest.TestCase):
    def test_quotes_keep_spaces(self):
        self.assertEqual(tokenize('COMMIT "Add login feature"'), ["COMMIT", "Add login feature"])
        self.assertEqual(tokenize("search --author='Alice Kim'"), ["search", "--author=Alice Kim"])

    def test_unclosed_quote_is_invalid(self):
        with self.assertRaises(MiniGitError):
            tokenize('commit "oops')


class RepositoryCommandTest(unittest.TestCase):
    def setUp(self):
        self.cli = make_cli()

    def test_commands_are_case_insensitive(self):
        self.assertIn("Initialized repository.", self.cli.execute('InIt "Alice"'))
        self.assertTrue(self.cli.execute("COMMIT first").startswith("[main "))

    def test_requires_init(self):
        self.assertIn("Not initialized", self.cli.execute("commit x"))

    def test_error_messages(self):
        self.cli.execute("init Alice")
        self.assertEqual(self.cli.execute("commit"), "Invalid args")
        self.assertEqual(self.cli.execute("commit a b"), "Invalid args")
        self.assertEqual(self.cli.execute('commit ""'), "Invalid args")
        self.assertEqual(self.cli.execute("log --sort-by=size"), "Invalid args")
        self.assertEqual(self.cli.execute("search --author="), "Invalid args")
        self.assertEqual(self.cli.execute("switch nope"), "Unknown branch: nope")
        self.assertEqual(self.cli.execute("ancestors zzz"), "Unknown commit: zzz")
        self.assertEqual(self.cli.execute("path zzz yyy"), "Unknown commit: zzz")
        self.assertEqual(self.cli.execute("frobnicate"), "Unknown command: frobnicate")

    def test_branch_and_switch(self):
        self.cli.execute("init Alice")
        root = commit(self.cli, "Initial commit")
        self.assertEqual(self.cli.execute("branch feature"), "Created branch: feature")
        self.assertEqual(self.cli.execute("branch feature"), "Branch already exists: feature")
        self.assertEqual(self.cli.execute("switch feature"), "Switched to branch: feature")
        child = commit(self.cli, "Add login feature")
        graph = self.cli.repo.graph
        self.assertEqual(graph.get(child).parents, (root,))
        self.assertEqual(self.cli.repo.branches, {"main": root, "feature": child})

    def test_hashes_are_unique(self):
        self.cli.execute("init Alice")
        hashes = {commit(self.cli, "same message") for _ in range(300)}
        self.assertEqual(len(hashes), 300)

    def test_exit_stops_repl(self):
        self.cli.execute("QUIT")
        self.assertFalse(self.cli.running)


class HistoryTest(unittest.TestCase):
    """main:    a - b
    feature:     \\- c - d      (c, d는 Bob이 작성)
    """

    def setUp(self):
        self.cli = make_cli()
        self.cli.execute("init Alice")
        self.a = commit(self.cli, "Initial commit")
        self.cli.execute("branch feature")
        self.b = commit(self.cli, "Add payment feature")
        self.cli.execute("switch feature")
        self.cli.execute("init Bob")
        self.c = commit(self.cli, "Add login feature")
        self.d = commit(self.cli, "Fix login bug.")

    def test_log_lists_parents_before_children(self):
        order = [c.hash for c in self.cli.repo.log()]
        self.assertEqual(len(order), 4)
        position = {h: i for i, h in enumerate(order)}
        for c in self.cli.repo.graph.all_commits():
            for parent in c.parents:
                self.assertLess(position[parent], position[c.hash])

    def test_log_sorted_by_date_and_author(self):
        by_date = [c.hash for c in self.cli.repo.log("date")]
        self.assertEqual(by_date, [self.a, self.b, self.c, self.d])
        by_author = [c.author for c in self.cli.repo.log("author")]
        self.assertEqual(by_author, ["Alice", "Alice", "Bob", "Bob"])
        self.assertIn(f"commit {self.a} (Alice, ", self.cli.execute("LOG --SORT-BY=DATE"))

    def test_ancestors(self):
        self.assertEqual([c.hash for c in self.cli.repo.ancestors(self.d)], [self.c, self.a])
        self.assertEqual(self.cli.execute(f"ancestors {self.a}"), "No ancestors.")

    def test_path_treats_edges_as_undirected(self):
        self.assertEqual(self.cli.repo.path(self.b, self.d), [self.b, self.a, self.c, self.d])
        self.assertEqual(self.cli.repo.path(self.a, self.a), [self.a])
        self.assertEqual(self.cli.execute(f"path {self.a} {self.b}"), f"Path: {self.a} -> {self.b}")

    def test_no_path_between_unrelated_histories(self):
        cli = make_cli()
        cli.execute("init Alice")
        cli.execute("branch other")  # 커밋이 하나도 없을 때 만든 브랜치
        first = commit(cli, "root on main")
        cli.execute("switch other")
        second = commit(cli, "root on other")
        self.assertEqual(cli.execute(f"path {first} {second}"), "No path")

    def test_search_by_keyword_and_author(self):
        self.assertIn(f"- {self.c}: Add login feature", self.cli.execute("search LOGIN"))
        self.assertIn("Found 2 commits:", self.cli.execute("search login"))
        self.assertIn("Found 1 commit:", self.cli.execute("search bug"))
        self.assertIn("Found 2 commits:", self.cli.execute('search "add feature"'))
        self.assertEqual(self.cli.execute("search nothing"), "No commits found.")
        bob = [c.hash for c in self.cli.repo.search_author("Bob")]
        self.assertEqual(bob, [self.c, self.d])
        self.assertIn("Found 2 commits:", self.cli.execute("search --author=Alice"))


class MultiParentGraphTest(unittest.TestCase):
    """부모가 2개인 커밋이 있는 그래프(다이아몬드): a <- b, a <- c, (b, c) <- m"""

    def setUp(self):
        self.graph = CommitGraph()
        self.a = self.graph.add_commit("a", "Alice", 1.0).hash
        self.b = self.graph.add_commit("b", "Alice", 2.0, [self.a]).hash
        self.c = self.graph.add_commit("c", "Alice", 3.0, [self.a]).hash
        self.m = self.graph.add_commit("m", "Alice", 4.0, [self.b, self.c]).hash

    def test_unknown_parent_is_rejected(self):
        with self.assertRaises(MiniGitError):
            self.graph.add_commit("x", "Alice", 5.0, ["nope"])

    def test_topological_order(self):
        order = [c.hash for c in self.graph.topological_order()]
        self.assertEqual(order, [self.a, self.b, self.c, self.m])

    def test_ancestors_are_listed_once(self):
        self.assertEqual(self.graph.ancestors(self.m), [self.b, self.c, self.a])

    def test_path_tie_picks_lexicographically_smallest(self):
        self.assertEqual(
            self.graph.shortest_path(self.a, self.m), [self.a, min(self.b, self.c), self.m]
        )
        self.assertEqual(
            self.graph.shortest_path(self.b, self.c), [self.b, min(self.a, self.m), self.c]
        )


class SortingTest(unittest.TestCase):
    def test_sorts_numbers(self):
        data = [(i * 7919) % 101 for i in range(500)]
        result = merge_sort(data)
        self.assertEqual(len(result), len(data))
        self.assertTrue(all(result[i - 1] <= result[i] for i in range(1, len(result))))
        self.assertEqual(merge_sort([]), [])
        self.assertEqual(merge_sort([3, 1, 2]), [1, 2, 3])

    def test_key_and_stability(self):
        records = [("b", 1), ("a", 2), ("b", 3), ("a", 4), ("a", 5)]
        expected = [("a", 2), ("a", 4), ("a", 5), ("b", 1), ("b", 3)]
        self.assertEqual(merge_sort(records, key=lambda r: r[0]), expected)
        self.assertEqual(records[0], ("b", 1))  # 원본은 그대로


if __name__ == "__main__":
    unittest.main()

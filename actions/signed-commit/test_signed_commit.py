"""Unit tests for signed_commit.py's retry on a not-yet-replicated tree.

The live self-test (signed-commit-selftest.yml) cannot provoke GitHub's
replication lag, so create_commit is tested here against a stubbed api().
Run with: python3 -m unittest discover -s actions/signed-commit
"""
import os
import unittest
from unittest import mock

os.environ.setdefault("SC_TOKEN", "test-token")
os.environ.setdefault("SC_REPOSITORY", "owner/repo")
os.environ.setdefault("SC_BRANCH", "main")
os.environ.setdefault("SC_MESSAGE", "test commit")

import signed_commit  # noqa: E402  (needs the environment above)

TREE_LAG = signed_commit.ApiError(422, '{"message":"Tree SHA does not exist","status":"422"}')


class CreateCommitTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(signed_commit.time, "sleep")
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    def test_retries_a_tree_that_has_not_replicated_yet(self):
        with mock.patch.object(signed_commit, "api", side_effect=[TREE_LAG, TREE_LAG, {"sha": "c0ffee"}]) as api:
            self.assertEqual(signed_commit.create_commit("t1", ["p1"]), "c0ffee")
        self.assertEqual(api.call_count, 3)
        api.assert_called_with("POST", "/repos/owner/repo/git/commits",
                               {"message": "test commit", "tree": "t1", "parents": ["p1"]})
        self.assertEqual(self.sleep.call_count, 2)

    def test_gives_up_after_the_last_try(self):
        lag = [TREE_LAG] * signed_commit.TREE_LAG_TRIES
        with mock.patch.object(signed_commit, "api", side_effect=lag) as api:
            with self.assertRaises(signed_commit.ApiError):
                signed_commit.create_commit("t1", [])
        self.assertEqual(api.call_count, signed_commit.TREE_LAG_TRIES)

    def test_any_other_422_is_an_answer(self):
        other = signed_commit.ApiError(422, '{"message":"Invalid request"}')
        with mock.patch.object(signed_commit, "api", side_effect=[other]) as api:
            with self.assertRaises(signed_commit.ApiError):
                signed_commit.create_commit("t1", [])
        self.assertEqual(api.call_count, 1)
        self.sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()

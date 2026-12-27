import copy
import unittest
from admission import admit_repository


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.valid = {"full_name": "owner/repo", "owner": {"login": "owner"}, "visibility": "public",
                      "private": False, "fork": False, "archived": False, "disabled": False,
                      "clone_url": "https://github.com/owner/repo.git", "default_branch": "main"}

    def test_only_complete_public_metadata_is_admitted(self):
        self.assertEqual(admit_repository(self.valid, "owner", "repo")["default_branch"], "main")
        for key in self.valid:
            candidate = copy.deepcopy(self.valid)
            del candidate[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                admit_repository(candidate, "owner", "repo")

    def test_private_fork_archived_foreign_and_redirects_are_refused(self):
        for change in ({"visibility": "private"}, {"private": True}, {"fork": True}, {"archived": True},
                       {"disabled": True}, {"owner": {"login": "organization"}},
                       {"full_name": "owner/other"}, {"clone_url": "https://attacker.invalid/repo.git"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                admit_repository(self.valid | change, "owner", "repo")

    def test_identifiers_cannot_escape_import_directory(self):
        for name in ("../repo", "-u/attacker", "repo\nprivate"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                admit_repository(self.valid, "owner", name)

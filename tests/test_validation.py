from __future__ import annotations

import unittest

from irvin_bot import REPO_ROOT
from irvin_bot.validation import validate_repo


class ValidationTests(unittest.TestCase):
    def test_repo_assets_validate(self) -> None:
        self.assertEqual(validate_repo(REPO_ROOT), [])


if __name__ == "__main__":
    unittest.main()

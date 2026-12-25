"""The tests patch names on modules they have imported; a page run must use those same modules."""
import pytest

import fresh_code


@pytest.fixture(autouse=True)
def _keep_the_imported_modules():
    fresh_code._seen = fresh_code.source_stamp()

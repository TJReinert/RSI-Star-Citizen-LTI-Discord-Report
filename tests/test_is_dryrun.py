import pytest

from lambda_function import is_dryrun


@pytest.mark.parametrize("event, expected", [
    ({}, False),
    ({'dryrun': "true"}, True),
    ({'dryrun': "TRUE"}, True),
    ({'dryrun': "YES"}, True),
    ({'dryrun': "Y"}, True),
    ({'dryrun': "false"}, False),
    ({'dryrun': "False"}, False),
    ({'dryrun': "NO"}, False),
    ({'dryrun': "N"}, False),
    ({'dryrun': True}, True),
    ({'dryrun': False}, False),
    ({'dryrun': None}, True),
    ({'dryrun': 1}, True),
])
def test_is_dryrun(event, expected):
    assert is_dryrun(event) is expected

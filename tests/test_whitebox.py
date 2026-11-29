"""White-box tests for validate_password (Task 2) - one test per independent path."""  # description
import os, sys  # standard libraries
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))  # make app.py importable
import pytest  # test framework
from app import validate_password  # function under test

SHORT = "Password must be at least 8 characters"  # message for decision 1
LONG = "Password must be at most 16 characters"  # message for decision 2
NODIG = "Password must contain a digit"  # message for decision 6
NOUP = "Password must contain an uppercase letter"  # message for decision 7


@pytest.mark.parametrize("pw, expected", [  # one row per independent path
    ("Passw0rd", []),  # P1: valid, loop sees upper, lower and digit characters
    ("Pa1", [SHORT]),  # P2: too short (decision 1 true)
    ("Passw0rdPassw0rdX", [LONG]),  # P3: too long (decision 2 true)
    ("", [SHORT, NODIG, NOUP]),  # P4: empty string, loop body never runs
    ("Password", [NODIG]),  # P5: no digit (decision 6 true, 7 false)
    ("passw0rd", [NOUP]),  # P6: no uppercase (decision 6 false, 7 true)
    ("12345678", [NOUP]),  # P7: loop only takes the digit branch
    ("abcdefgh", [NODIG, NOUP]),  # P8: loop only takes the 'other character' branch
])
def test_paths(pw, expected):  # run each path
    assert validate_password(pw) == expected  # compare actual and expected error list

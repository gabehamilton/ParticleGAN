"""Test session hygiene (fixer finding R4-1): never write bytecode, neither for v3 modules nor for the read-only
master 0.18.1 worktree that the tests import. Pytest's assertion rewriter and every later import honour this flag;
pt runs additionally pass `python -B` and PYTHONDONTWRITEBYTECODE=1."""
import sys

sys.dont_write_bytecode = True


def pytest_configure(config):
    """Register `slow` (tests/test_capacity.py: declared 20000-step capacity fits); deselect with -m "not slow"."""
    config.addinivalue_line("markers", "slow: runs a declared 20000-step capacity fit or a fresh process")

"""shared.run_bounded: a child stuck in the kernel must not hang the caller."""

import subprocess
import time

import pytest

import wifimimo_shared as shared


def test_returns_output_like_subprocess_run():
    res = shared.run_bounded(["sh", "-c", "echo out; echo err >&2; exit 3"], timeout=5)
    assert (res.returncode, res.stdout, res.stderr) == (3, "out\n", "err\n")


def test_times_out_like_subprocess_run():
    start = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        shared.run_bounded(["sleep", "30"], timeout=0.2)
    assert time.monotonic() - start < 3


def test_abandons_a_child_that_survives_sigkill(monkeypatch):
    # An `ip` blocked on RTNL (D state) ignores SIGKILL; subprocess.run would
    # then wait for it forever. Model that child: every wait times out.
    class Unkillable:
        def __init__(self, argv, **kw):
            self.killed = False
            self.returncode = None

        def communicate(self, timeout=None):
            assert timeout is not None, "unbounded wait on an unkillable child"
            raise subprocess.TimeoutExpired("ip", timeout)

        def kill(self):
            self.killed = True

    monkeypatch.setattr(shared.subprocess, "Popen", Unkillable)
    with pytest.raises(subprocess.TimeoutExpired):
        shared.run_bounded(["ip", "route"], timeout=0.01, reap_s=0.01)

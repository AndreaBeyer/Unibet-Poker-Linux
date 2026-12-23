import fcntl
import os
import runpy
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


LAUNCHER = Path(__file__).resolve().parents[1] / "unibet-poker-linux"
RUNTIME = "wine-11.0-amd64-wow64"
CLIENT = "Unibet Poker.exe"


class WineRecoveryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.root = home / "unibet-poker-linux"
        self.prefix = self.root / "wine-prefix"
        client = self.prefix / "drive_c" / "UnibetPoker" / CLIENT
        client.parent.mkdir(parents=True)
        client.touch()
        (self.root / "client-ready").touch()
        self.other = home / "betclic-prefix"
        self.other.mkdir()
        (self.other / "server-running").touch()
        self.marker = self.root / "wine-active"
        self.trace = self.root / "trace"
        self.env = dict(os.environ, XDG_DATA_HOME=str(home), WINEPREFIX=str(self.other),
                        DISPLAY="", WAYLAND_DISPLAY="")
        self.bin = self.root / RUNTIME / "bin"
        self.bin.mkdir(parents=True)
        self.stub("wine", """
test ! -e "$WINEPREFIX/server-running" || exit 99
: > "$WINEPREFIX/server-running"
printf 'launch\\n' >> "$WINEPREFIX/../trace"
exit "${EXIT_STATUS:-0}"
""")
        self.stub("wineserver", """
printf '%s\\n' "$1" >> "$WINEPREFIX/../trace"
case "$1" in
  -k)
    test "${FAIL_STOP:-0}" = 0 || exit 2
    test -e "$WINEPREFIX/server-running" || exit 1
    rm "$WINEPREFIX/server-running"
    ;;
  -w)
    test ! -e "$WINEPREFIX/server-running"
    ;;
  *) exit 99 ;;
esac
""")

    def stub(self, name, contents):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + contents)
        path.chmod(0o755)

    def invoke(self, **overrides):
        return subprocess.run([str(LAUNCHER), "--software"], env=dict(self.env, **overrides),
                              capture_output=True, text=True, timeout=10)

    def test_crash_cleanup_then_relaunch(self):
        failed = self.invoke(EXIT_STATUS="139")
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertIn("code 139", failed.stderr)
        self.assertFalse((self.prefix / "server-running").exists())
        self.assertFalse(self.marker.exists())
        self.assertTrue((self.other / "server-running").exists())
        restarted = self.invoke()
        self.assertEqual(restarted.returncode, 0, restarted.stderr)
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["launch", "-k", "-w", "launch", "-k", "-w"])

    def test_recovers_abandoned_session(self):
        self.marker.touch()
        (self.prefix / "server-running").touch()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["-k", "-w", "launch", "-k", "-w"])
        self.assertFalse(self.marker.exists())

    def test_normal_exit_defers_failed_cleanup_without_showing_an_error(self):
        closed = self.invoke(FAIL_STOP="1")
        self.assertEqual(closed.returncode, 0, closed.stderr)
        self.assertEqual(closed.stderr, "")
        self.assertTrue(self.marker.exists())
        self.assertIn("Nettoyage Wine reporté", (self.root / "launch.log").read_text())
        self.assertTrue((self.other / "server-running").exists())
        self.assertEqual(self.invoke().returncode, 0)
        self.assertFalse(self.marker.exists())

    def test_cleanup_failure_does_not_mask_a_crash(self):
        crashed = self.invoke(EXIT_STATUS="139", FAIL_STOP="1")
        self.assertEqual(crashed.returncode, 1)
        self.assertIn("code 139", crashed.stderr)
        self.assertTrue(self.marker.exists())

    def test_failed_startup_recovery_does_not_launch_the_client(self):
        self.marker.touch()
        (self.prefix / "server-running").touch()
        blocked = self.invoke(FAIL_STOP="1")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("Impossible d’arrêter le serveur Wine", blocked.stderr)
        self.assertEqual(self.trace.read_text().splitlines(), ["-k", "-w"])
        self.assertTrue(self.marker.exists())
        self.assertTrue((self.other / "server-running").exists())

    def test_already_closed_server_is_safe_even_if_stop_fails(self):
        self.marker.touch()
        result = self.invoke(FAIL_STOP="1")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(self.trace.read_text().splitlines(),
                         ["-k", "-w", "launch", "-k", "-w"])
        self.assertTrue((self.other / "server-running").exists())

    def test_stop_timeout_but_wait_confirms_exit(self):
        import subprocess
        env = {"WINEPREFIX": str(self.prefix), "WINESERVER": str(self.bin / "wineserver")}
        with patch("subprocess.run", side_effect=[
            subprocess.TimeoutExpired("wineserver -k", 5),
            subprocess.CompletedProcess([], 0),
        ]) as run:
            runpy.run_path(str(LAUNCHER))["stop_private_wine"](env)
        self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["-k", "-w"])

    def test_slow_wait_is_retried_but_persistent_timeout_fails(self):
        import subprocess
        env = {"WINEPREFIX": str(self.prefix), "WINESERVER": str(self.bin / "wineserver")}
        launcher = runpy.run_path(str(LAUNCHER))
        timeout = subprocess.TimeoutExpired("wineserver -w", 5)
        for last in (subprocess.CompletedProcess([], 0), timeout):
            with self.subTest(last=last), patch("subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0), timeout, last,
            ]) as run:
                if last is timeout:
                    with self.assertRaises(launcher["LauncherError"]):
                        launcher["stop_private_wine"](env)
                else:
                    launcher["stop_private_wine"](env)
                self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["-k", "-w", "-w"])

    def test_does_not_clean_session_owned_by_another_launcher(self):
        self.marker.touch()
        with (self.root / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = self.invoke()
        self.assertEqual(result.returncode, 1)
        self.assertIn("déjà ouvert", result.stderr)
        self.assertTrue(self.marker.exists())
        self.assertFalse(self.trace.exists())

    def test_does_not_stop_a_live_client_without_launcher_lock(self):
        self.marker.touch()
        (self.prefix / "server-running").touch()
        live = subprocess.Popen([CLIENT, "30"], executable="/bin/sleep",
                                env=dict(self.env, WINEPREFIX=str(self.prefix)))
        try:
            result = self.invoke()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("déjà ouvert", result.stdout)
            self.assertTrue(self.marker.exists())
            self.assertFalse(self.trace.exists())
            self.assertIsNone(live.poll())
        finally:
            live.terminate()
            live.wait(timeout=5)

import runpy
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from types import SimpleNamespace

LAUNCHER = runpy.run_path(str(Path(__file__).absolute().parents[1] / "unibet-poker-linux"))


class WindowActivationTest(unittest.TestCase):
    def test_selects_only_viewable_window_owned_by_the_new_client(self):
        from Xlib import X
        connection, root = Mock(), Mock()
        connection.screen.return_value.root = root
        root.get_full_property.return_value = SimpleNamespace(value=[0x123, 0x456, 0x789, 0xabc])
        connection.intern_atom.side_effect = lambda name: name
        windows = [Mock(id=w) for w in [0x123, 0x456, 0x789, 0xabc]]
        for window in windows:
            window.get_wm_class.return_value = ("unibet poker.exe", "unibet poker.exe")
            window.get_full_property.return_value = SimpleNamespace(value=[42])
            window.get_attributes.return_value.map_state = X.IsViewable
        windows[0].get_wm_class.return_value = ("other.exe", "other.exe")
        windows[1].get_full_property.return_value = SimpleNamespace(value=[99])
        windows[2].get_attributes.return_value.map_state = X.IsUnmapped
        connection.create_resource_object.side_effect = windows
        with patch("Xlib.display.Display", return_value=connection):
            self.assertEqual(LAUNCHER["client_window_id"](42, {"DISPLAY": ":0"}), "0xabc")
        self.assertIsNone(LAUNCHER["client_window_id"](42, {}))

    def test_one_activation_for_matching_window_only_and_original_timestamp(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from Xlib import X, Xatom
        root, window, connection = Mock(), Mock(), Mock()
        connection.screen.return_value.root = root
        connection.create_resource_object.return_value = window
        connection.intern_atom.side_effect = lambda name: name
        window.id = 0x456
        window.get_wm_class.return_value = ("unibet poker.exe", "unibet poker.exe")
        window.get_full_property.return_value = SimpleNamespace(value=[42])
        window.get_attributes.return_value.map_state = X.IsViewable
        root.get_full_property.return_value = SimpleNamespace(value=[0x123])
        with patch("Xlib.display.Display", return_value=connection), patch("Xlib.protocol.event.ClientMessage") as event:
            request = LAUNCHER["request_client_activation"]
            request("0x456", 42, {"DISPLAY": ":0", "DESKTOP_STARTUP_ID": "launcher_TIME12345"})
            event.assert_called_once_with(window=window, client_type="_NET_ACTIVE_WINDOW", data=(32, [1, 12345, 0, 0, 0]))
            root.send_event.assert_called_once_with(event.return_value, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            window.get_full_property.assert_called_once_with("_NET_WM_PID", Xatom.CARDINAL)
            # Do not activate an already focused window or a reused ID.
            root.send_event.reset_mock()
            root.get_full_property.return_value = SimpleNamespace(value=[window.id])
            request("0x456", 42, {"DISPLAY": ":0"})
            root.get_full_property.return_value = SimpleNamespace(value=[0x123])
            window.get_full_property.return_value = SimpleNamespace(value=[99])
            request("0x456", 42, {"DISPLAY": ":0"})
            root.send_event.assert_not_called()

    def test_unavailable_x_server_does_not_break_launch(self):
        from Xlib import error
        with patch("Xlib.display.Display", side_effect=error.DisplayConnectionError(":0", "unavailable")):
            LAUNCHER["request_client_activation"]("0x456", 42, {"DISPLAY": ":0"})

    def test_launch_requests_focus_once_and_never_after_deadline(self):
        wait = LAUNCHER["wait_for_client"]
        process = Mock(pid=42)
        process.poll.return_value = None
        process.wait.return_value = 0
        for times, expected_calls in [([10, 11, 12], 1), ([10, 11, 45], 0)]:
            with patch.dict(wait.__globals__, {"client_window_id": Mock(return_value="0x456"), "request_client_activation": Mock()}), patch("time.monotonic", side_effect=times):
                self.assertEqual(wait(process, {"DISPLAY": ":0"}), 0)
                self.assertEqual(wait.__globals__["request_client_activation"].call_count, expected_calls)
        with patch.dict(wait.__globals__, {"client_window_id": Mock(), "request_client_activation": Mock()}):
            self.assertEqual(wait(process, {}), 0)
            wait.__globals__["client_window_id"].assert_not_called()

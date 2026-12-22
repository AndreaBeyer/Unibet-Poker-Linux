import contextlib
import io
import os
from pathlib import Path
import re
import runpy
import struct
import tempfile
import unittest
from unittest.mock import Mock, MagicMock, patch

LAUNCHER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "unibet-poker-linux"))
GLOBALS = LAUNCHER["main"].__globals__


def fixture(version, name="Unibet Poker"):
    def pad(data):
        return data + bytes(-len(data) % 4)

    def node(key, value=b"", children=(), kind=1):
        header = struct.pack("<HHH", 0, len(value)//2 if kind == 1 else len(value), kind)
        body = pad(header + (key+"\0").encode("utf-16le")) + value
        if children:
            body = pad(body) + b"".join(pad(child) for child in children)
        return struct.pack("<H", len(body)) + body[2:]

    def string(key, value):
        return node(key, (value+"\0").encode("utf-16le"))

    data = node("VS_VERSION_INFO", children=(
        node("StringFileInfo", children=(
            node("040904B0", children=(string("ProductName", name), string("ProductVersion", version))),
        )),
    ), kind=0)
    # PE32+ header and resource type/name/language hierarchy with one version entry.
    header = bytearray(4096)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 128)
    header[128:132] = b"PE\0\0"
    struct.pack_into("<H", header, 134, 1)
    struct.pack_into("<H", header, 148, 240)
    struct.pack_into("<H", header, 152, 0x20b)
    resource = bytearray(88) + data
    for at, ident, target in [(0,16,0x80000018), (24,1,0x80000030), (48,1033,72)]:
        struct.pack_into("<HHII", resource, at+12, 0, 1, ident, target)
    struct.pack_into("<IIII", resource, 72, 0x1000+88, len(data), 0, 0)
    struct.pack_into("<II", header, 152+112+16, 0x1000, len(resource))
    section = 152+240
    header[section:section+8] = b".rsrc\0\0\0"
    struct.pack_into("<IIII", header, section+8, len(resource), 0x1000, len(resource), 4096)
    return bytes(header)+resource


class VersionTest(unittest.TestCase):
    def test_reads_version_resources_not_unrelated_strings(self):
        blob = fixture("3.60.1", "Unibet Poker")
        self.assertEqual(LAUNCHER["pe_version"](lambda start,n: blob[start:start+n]), (3,60,1))
        blob = fixture("3.60.1", "Other Product")
        with self.assertRaises(LAUNCHER["LauncherError"]):
            LAUNCHER["pe_version"](lambda start,n: blob[start:start+n])

    def test_malformed_pe_does_not_produce_version(self):
        for blob in (b"MZ", fixture("invalid"), fixture("3.60.1")[:4097]):
            with self.subTest(length=len(blob)), self.assertRaises((LAUNCHER["LauncherError"], ValueError, struct.error)):
                LAUNCHER["pe_version"](lambda start,n: blob[start:start+n])

    def test_remote_reads_only_header_and_resource(self):
        blob = fixture("3.60.1")
        requests = []
        def open_range(req, timeout):
            first,last = map(int,re.fullmatch(r"bytes=(\d+)-(\d+)",req.get_header("Range")).groups())
            requests.append((first,last))
            if len(requests)>1:
                self.assertEqual(req.get_header("If-match"), '"a"')
            response = io.BytesIO(blob[first:last+1])
            response.status = 206
            response.headers = {"ETag": '"a"', "Content-Range": f"bytes {first}-{last}/{len(blob)+10_000_000}"}
            return response
        with patch("urllib.request.build_opener", return_value=Mock(open=open_range)):
            self.assertEqual(LAUNCHER["remote_client_version"](), (3,60,1))
        self.assertEqual(requests,[(0,4095),(4096,len(blob)-1)])

    def test_ignored_range_body_never_read(self):
        response = MagicMock(status=200,headers={"Content-Length":"148044856"})
        response.__enter__.return_value = response
        with patch("urllib.request.build_opener",return_value=Mock(open=Mock(return_value=response))):
            with self.assertRaises(LAUNCHER["LauncherError"]):
                LAUNCHER["remote_client_version"]()
        response.read.assert_not_called()

    def test_changed_etag_discarded(self):
        blob=fixture("3.60.1")
        response=io.BytesIO(blob[:4096])
        response.status=206
        response.headers={"ETag":'"a"',"Content-Range":f"bytes 0-4095/{len(blob)}"}
        second=MagicMock(status=206,headers={"ETag":'"b"', "Content-Range":f"bytes 4096-{len(blob)-1}/{len(blob)}"})
        second.__enter__.return_value=second
        with patch("urllib.request.build_opener",return_value=Mock(open=Mock(side_effect=[response, second]))):
            with self.assertRaises(LAUNCHER["LauncherError"]):
                LAUNCHER["remote_client_version"]()
        second.read.assert_not_called()

    def test_compare_newer_same_older_offline(self):
        with tempfile.TemporaryDirectory() as d:
            client=Path(d)/"client.exe"
            client.write_bytes(fixture("3.9.1"))
            for latest,expected in [((3,60,1),("3.9.1","3.60.1")),((3,9,1),None),((3,8,1),None)]:
                with self.subTest(latest=latest), patch.dict(GLOBALS,{"remote_client_version":lambda: latest}):
                    self.assertEqual(LAUNCHER["available_update"](client),expected)
            with patch.dict(GLOBALS,{"remote_client_version":Mock(side_effect=OSError("offline"))}):
                self.assertIsNone(LAUNCHER["available_update"](client))


class PromptTest(unittest.TestCase):
    def test_normal_menu_launch_choices(self):
        for versions, decision in [(("3.59.0","3.60.1"),0),(("3.59.0","3.60.1"),1),(None,0)]:
            with self.subTest(versions=versions,decision=decision), tempfile.TemporaryDirectory() as d:
                root=Path(d)
                client=LAUNCHER["installed_client"](root)
                client.parent.mkdir(parents=True)
                client.touch()
                (root/"client-ready").touch()
                wine=root/"wine/bin/wine"
                install=Mock()
                dialog=Mock(return_value=decision)
                popen=Mock(return_value=Mock(wait=Mock(return_value=0)))
                funcs={"data_root":lambda:root,"available_update":lambda client:versions,
                       "dialog":dialog,"ensure_wine":lambda root:wine,"install_client":install,
                       "client_running":lambda root:False,"recover_private_wine":Mock(),
                       "progress":lambda enabled:contextlib.nullcontext(),
                       "private_wine_session":lambda *args:contextlib.nullcontext(),
                       "install_client_icon":Mock()}
                with patch.dict(GLOBALS,funcs), patch("sys.argv",["launcher","--software"]), \
                     patch.dict(os.environ,{"DISPLAY":":test"}), patch("shutil.which",return_value="/fake/zenity"), \
                     patch("subprocess.Popen",popen):
                    self.assertEqual(LAUNCHER["main"](),0)
                if versions:
                    dialog.assert_called_once()
                    self.assertIn("3.60.1",dialog.call_args.args[1])
                    if decision:
                        install.assert_not_called()
                        popen.assert_not_called()
                    else:
                        install.assert_called_once()
                        self.assertTrue(install.call_args.kwargs["update"])
                        popen.assert_called_once()
                else:
                    dialog.assert_not_called()
                    install.assert_not_called()
                    popen.assert_called_once()

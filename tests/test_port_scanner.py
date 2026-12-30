import json
import queue
import socket
import threading
from unittest.mock import patch

import pytest

from autotoolkit.cli import main
from autotoolkit.commands.port_scanner import port_scanner, scan_port, worker


def test_scan_port_open():
    with patch("socket.socket.connect_ex", return_value=0):
        open_ports = []
        scan_port("127.0.0.1", 80, 1, open_ports, False, 0)
        assert 80 in open_ports


def test_scan_port_closed():
    with patch("socket.socket.connect_ex", return_value=1):
        open_ports = []
        scan_port("127.0.0.1", 80, 1, open_ports, False, 0)
        assert 80 not in open_ports


def test_scan_port_handles_socket_error():
    with patch("socket.socket.connect_ex", side_effect=socket.error("boom")):
        open_ports = []
        # should not raise
        scan_port("127.0.0.1", 80, 1, open_ports, False, 0)
        assert open_ports == []


def test_port_scanner_scans_full_range():
    with patch("autotoolkit.commands.port_scanner.scan_port", side_effect=lambda host, port, timeout, open_ports, verbose, delay: open_ports.append(port)):
        open_ports = port_scanner("127.0.0.1", 1, 50, timeout=1, max_threads=10, verbose=False, delay=0)
        assert sorted(open_ports) == list(range(1, 51))


def test_port_scanner_rejects_invalid_range_via_cli():
    with pytest.raises(SystemExit):
        main(["localhost", "100", "1"])


def test_worker_never_blocks_on_an_empty_queue():
    class Racy(queue.Queue):
        def empty(self):  # what a thread sees just before another takes the last port
            return False

    thread = threading.Thread(target=worker, args=("h", Racy(), 1, [], False, 0), daemon=True)
    thread.start()
    thread.join(2)
    assert not thread.is_alive()


def test_portscan_unknown_host_is_an_error(monkeypatch):
    def fail(*_args, **_kwargs):
        raise socket.gaierror("unknown")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(SystemExit, match="Can't resolve"):
        main(["portscan", "nope.invalid", "1", "2"])


@pytest.mark.parametrize("name", ["r.json", "r.csv"])
def test_portscan_finds_port_and_saves_without_format(tmp_path, name):
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        main(["portscan", "127.0.0.1", str(port), str(port), "--output", str(tmp_path / name)])
    text = (tmp_path / name).read_text()
    if name.endswith("json"):
        assert json.loads(text) == {"host": "127.0.0.1", "open_ports": [port]}
    else:
        assert text.split() == ["Host,Open", "Port", f"127.0.0.1,{port}"]

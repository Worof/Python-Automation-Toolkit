import socket
from unittest.mock import patch

from autotoolkit.port_scanner import port_scanner, scan_port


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
    with patch("autotoolkit.port_scanner.scan_port", side_effect=lambda host, port, timeout, open_ports, verbose, delay: open_ports.append(port)):
        open_ports = port_scanner("127.0.0.1", 1, 50, timeout=1, max_threads=10, verbose=False, delay=0)
        assert sorted(open_ports) == list(range(1, 51))


def test_port_scanner_rejects_invalid_range_via_cli():
    from autotoolkit.port_scanner import main
    import pytest

    with pytest.raises(SystemExit):
        main(["localhost", "100", "1"])

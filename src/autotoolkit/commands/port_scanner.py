"""A simple multi-threaded TCP port scanner."""

from __future__ import annotations

import argparse
import csv
import json
import socket
import threading
import time
from queue import Empty, Queue
from typing import List, Optional

from .._common import atomic_path

print_lock = threading.Lock()


def scan_port(host: str, port: int, timeout: float, open_ports: List[int], verbose: bool, delay: float) -> None:
    """Scan a single port on the given host using a fresh socket."""
    if delay:
        time.sleep(delay)
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        try:
            result = s.connect_ex((host, port))
            if result == 0:
                with print_lock:
                    open_ports.append(port)
                    if verbose:
                        print(f"Port {port} is open on {host}.")
        except socket.error as e:
            if verbose:
                print(f"Error scanning port {port}: {e}")


def worker(host: str, port_queue: Queue, timeout: float, open_ports: List[int], verbose: bool, delay: float) -> None:
    while True:
        # Not empty() + get(): another thread can take the last port in between,
        # which would leave this one waiting forever.
        try:
            port = port_queue.get_nowait()
        except Empty:
            return
        scan_port(host, port, timeout, open_ports, verbose, delay)


def resolve_host(host: str) -> str:
    """Return an IP address for host, preferring IPv4. Raises socket.gaierror."""
    addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    addresses.sort(key=lambda entry: entry[0] != socket.AF_INET)
    return addresses[0][4][0]


def port_scanner(
    host: str,
    start_port: int,
    end_port: int,
    timeout: float = 1.0,
    max_threads: int = 100,
    verbose: bool = False,
    delay: float = 0.0,
) -> List[int]:
    """Scan host over [start_port, end_port] and return the open ports, sorted."""
    if max_threads < 1:
        raise ValueError("max_threads must be at least 1")
    address = resolve_host(host)
    open_ports: List[int] = []
    port_queue: Queue = Queue()
    for port in range(start_port, end_port + 1):
        port_queue.put(port)

    threads = []
    for _ in range(min(max_threads, port_queue.qsize())):
        t = threading.Thread(target=worker, args=(address, port_queue, timeout, open_ports, verbose, delay))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    return sorted(open_ports)


def save_results(host: str, open_ports: List[int], output_file: str, file_format: str) -> None:
    with atomic_path(output_file) as temporary:
        with open(temporary, "w", newline="", encoding="utf-8") as f:
            if file_format == "csv":
                writer = csv.writer(f)
                writer.writerow(["Host", "Open Port"])
                writer.writerows([host, port] for port in open_ports)
            else:
                json.dump({"host": host, "open_ports": open_ports}, f, indent=2)


def build_parser(prog: Optional[str] = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="A simple multi-threaded port scanner.")
    parser.add_argument("host", help="Host to scan.")
    parser.add_argument("start_port", type=int, help="Start of the port range to scan.")
    parser.add_argument("end_port", type=int, help="End of the port range to scan.")
    parser.add_argument("--timeout", type=float, default=1.0, help="Connection timeout per port in seconds.")
    parser.add_argument("--threads", type=int, default=100, help="Maximum number of threads to use.")
    parser.add_argument("--verbose", action="store_true", help="Increase output verbosity.")
    parser.add_argument("--output", type=str, help="Output file to save the scan results.")
    parser.add_argument("--format", type=str, choices=["json", "csv"], help="Format of the output file (default: from its extension, else json).")
    parser.add_argument("--delay", type=float, default=0.0, help="Delay between scans in seconds.")
    return parser


def main(argv: Optional[List[str]] = None, prog: Optional[str] = None) -> None:
    args = build_parser(prog).parse_args(argv)

    if args.start_port < 1 or args.end_port > 65535 or args.end_port < args.start_port:
        raise SystemExit(
            "Invalid port range. Ports should be between 1 and 65535, and start_port <= end_port."
        )

    if args.threads < 1 or args.timeout <= 0 or args.delay < 0:
        raise SystemExit("--threads must be at least 1, --timeout above 0 and --delay 0 or more.")

    try:
        open_ports = port_scanner(
            args.host, args.start_port, args.end_port, args.timeout, args.threads, args.verbose, args.delay
        )
    except socket.gaierror as e:
        raise SystemExit(f"Can't resolve host '{args.host}': {e}")

    if args.output:
        file_format = args.format or ("csv" if args.output.lower().endswith(".csv") else "json")
        save_results(args.host, open_ports, args.output, file_format)

    if open_ports:
        print(f"\nOpen ports on {args.host}: {open_ports}")
    else:
        print(f"\nNo open ports found on {args.host} within the range {args.start_port}-{args.end_port}.")


if __name__ == "__main__":
    main()

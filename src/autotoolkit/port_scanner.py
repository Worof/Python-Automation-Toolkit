"""A simple multi-threaded TCP port scanner."""

from __future__ import annotations

import argparse
import csv
import json
import socket
import threading
import time
from queue import Queue
from typing import List, Optional

print_lock = threading.Lock()


def scan_port(host: str, port: int, timeout: float, open_ports: List[int], verbose: bool, delay: float) -> None:
    """Scan a single port on the given host using a fresh socket."""
    if delay:
        time.sleep(delay)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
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
    while not port_queue.empty():
        port = port_queue.get()
        scan_port(host, port, timeout, open_ports, verbose, delay)
        port_queue.task_done()


def port_scanner(
    host: str,
    start_port: int,
    end_port: int,
    timeout: float = 1.0,
    max_threads: int = 100,
    verbose: bool = False,
    delay: float = 0.0,
) -> List[int]:
    """Scan host over [start_port, end_port] and return the open ports."""
    open_ports: List[int] = []
    port_queue: Queue = Queue()
    for port in range(start_port, end_port + 1):
        port_queue.put(port)

    threads = []
    for _ in range(min(max_threads, port_queue.qsize())):
        t = threading.Thread(target=worker, args=(host, port_queue, timeout, open_ports, verbose, delay))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    return open_ports


def save_results(host: str, open_ports: List[int], output_file: str, file_format: str) -> None:
    if file_format == "json":
        with open(output_file, "w") as f:
            json.dump({"host": host, "open_ports": open_ports}, f, indent=2)
    elif file_format == "csv":
        with open(output_file, mode="w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Host", "Open Port"])
            for port in open_ports:
                writer.writerow([host, port])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="A simple multi-threaded port scanner.")
    parser.add_argument("host", help="Host to scan.")
    parser.add_argument("start_port", type=int, help="Start of the port range to scan.")
    parser.add_argument("end_port", type=int, help="End of the port range to scan.")
    parser.add_argument("--timeout", type=float, default=1.0, help="Connection timeout per port in seconds.")
    parser.add_argument("--threads", type=int, default=100, help="Maximum number of threads to use.")
    parser.add_argument("--verbose", action="store_true", help="Increase output verbosity.")
    parser.add_argument("--output", type=str, help="Output file to save the scan results.")
    parser.add_argument("--format", type=str, choices=["json", "csv"], help="Format of the output file.")
    parser.add_argument("--delay", type=float, default=0.0, help="Delay between scans in seconds.")
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    args = build_parser().parse_args(argv)

    if args.start_port < 1 or args.end_port > 65535 or args.end_port < args.start_port:
        raise SystemExit(
            "Invalid port range. Ports should be between 1 and 65535, and start_port <= end_port."
        )

    open_ports = port_scanner(
        args.host, args.start_port, args.end_port, args.timeout, args.threads, args.verbose, args.delay
    )

    if args.output and args.format:
        save_results(args.host, open_ports, args.output, args.format)

    if open_ports:
        print(f"\nOpen ports on {args.host}: {sorted(open_ports)}")
    else:
        print(f"\nNo open ports found on {args.host} within the range {args.start_port}-{args.end_port}.")


if __name__ == "__main__":
    main()

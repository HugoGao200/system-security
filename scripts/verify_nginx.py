#!/usr/bin/env python3
"""Verify the bundled Nginx rules using an isolated loopback-only instance."""

import argparse
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time


BLOCKED_PATHS = [
    "/.env", "/.env.production", "/.git/config", "/nested/.secret",
    "/data.JSON", "/backup.sql", "/backup.tar.gz", "/backup.tar.bz2",
    "/backup.zip/extra", "/keys/private.pem", "/keys/server.key",
    "/composer.lock", "/package.json", "/Dockerfile", "/Dockerfile.production",
    "/docker-compose.yml", "/requirements.txt", "/Gemfile", "/phpinfo.php",
    "/info.php", "/test.php", "/%2eenv", "/public/../.env",
    "/public/.env", "/public/private.key", "/public/backup.ZIP",
    "/public/package.json", "/cert.pfx", "/database.sqlite3", "/file.ini",
    "/compose.yaml", "/yarn.lock", "/pnpm-lock.yaml", "/file.json?download=1",
]
ALLOWED_PATHS = [
    "/", "/health", "/assets/app.js", "/assets/app.css", "/images/logo.png",
    "/api/orders", "/public/app.js", "/api/search?q=backup.sql",
    "/api/reports?format=json",
]
ROUTE_MARKERS = [b"exact-match", b"prefix-match", b"normal-route"]


def quoted_path(path):
    value = str(path)
    if any(character in value for character in ["\r", "\n", "$", "\x00"]):
        raise ValueError("Nginx test paths must not contain control characters or dollar signs")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def verify(nginx, directory, report):
    assets = Path(__file__).resolve().parents[1] / "assets" / "nginx"
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    config = directory / "nginx.conf"
    config.write_text(
        f"""error_log {quoted_path(directory / 'error.log')};
pid {quoted_path(directory / 'nginx.pid')};
events {{ worker_connections 64; }}
http {{
    access_log off;
    client_body_temp_path {quoted_path(directory / 'client')};
    proxy_temp_path {quoted_path(directory / 'proxy')};
    fastcgi_temp_path {quoted_path(directory / 'fastcgi')};
    uwsgi_temp_path {quoted_path(directory / 'uwsgi')};
    scgi_temp_path {quoted_path(directory / 'scgi')};
    include {quoted_path(assets / 'security-http.conf')};
    server {{
        listen 127.0.0.1:{port};
        include {quoted_path(assets / 'security-server.conf')};
        location = /package.json {{ return 200 "exact-match"; }}
        location ^~ /public/ {{ return 200 "prefix-match"; }}
        location / {{ return 200 "normal-route"; }}
    }}
}}
""",
        encoding="utf-8",
    )
    command = [nginx, "-p", str(directory), "-c", str(config)]
    syntax = subprocess.run(command + ["-t"], capture_output=True, text=True, timeout=10)
    report["syntax_check"] = {
        "passed": syntax.returncode == 0,
        "diagnostic": syntax.stdout + syntax.stderr,
    }
    syntax.check_returncode()
    process = subprocess.Popen(command + ["-g", "daemon off;"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for attempt in range(100):
            if process.poll() is not None:
                raise RuntimeError("Isolated Nginx exited during startup")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("Isolated Nginx did not start")

        cases = [("GET", path, 404) for path in BLOCKED_PATHS]
        cases += [("GET", path, 200) for path in ALLOWED_PATHS]
        cases += [
            ("HEAD", "/.env", 404),
            ("HEAD", "/assets/app.js", 200),
            ("POST", "/data.json", 404),
            ("OPTIONS", "/backup.zip", 404),
        ]
        report["expected_tests"] = len(cases)
        for number, (method, path, expected) in enumerate(cases, start=1):
            result = {
                "case_id": f"SEC-002-T{number:02d}",
                "method": method,
                "path": path,
                "expected_status": expected,
                "passed": False,
            }
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                connection.request(method, path)
                response = connection.getresponse()
                body = response.read()
                result["actual_status"] = response.status
                result["body_length"] = len(body)
                result["route_marker_found"] = any(marker in body for marker in ROUTE_MARKERS)
                if response.status != expected:
                    raise AssertionError("Unexpected response status")
                if method == "HEAD":
                    if body:
                        raise AssertionError("HEAD response contained a body")
                elif expected == 404:
                    if result["route_marker_found"]:
                        raise AssertionError("Blocked path reached a synthetic application route")
                else:
                    expected_body = b"prefix-match" if path.startswith("/public/") else b"normal-route"
                    if body != expected_body:
                        raise AssertionError("Normal path did not reach its expected route")
                result["passed"] = True
            except (OSError, http.client.HTTPException, AssertionError) as error:
                result["error"] = str(error)
            finally:
                connection.close()
                report["tests"].append(result)
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        log = directory / "error.log"
        if log.exists():
            report["nginx_log_tail"] = log.read_text(encoding="utf-8", errors="replace")[-4000:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nginx", default="nginx", help="Nginx executable name or path")
    parser.add_argument("--output", type=Path, default=Path("work/security-tests/nginx.json"))
    args = parser.parse_args()
    report = {
        "control_id": "SEC-002",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "scope": "bundled-rules-isolated-loopback",
        "passed": False,
        "tests": [],
    }
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        nginx = shutil.which(args.nginx)
        if not nginx:
            raise FileNotFoundError("Nginx was not found. Set --nginx to an installed executable.")
        version = subprocess.run([nginx, "-v"], capture_output=True, text=True, timeout=5, check=True)
        report["nginx_version"] = (version.stdout + version.stderr).strip()
        with tempfile.TemporaryDirectory(prefix="nginx-check-", dir=output.parent) as temporary:
            verify(nginx, Path(temporary), report)
        report["passed"] = bool(report["tests"]) and all(result["passed"] for result in report["tests"])
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["executed_tests"] = len(report["tests"])
    report["passed_tests"] = sum(result["passed"] for result in report["tests"])
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    status = "PASS" if report["passed"] else "FAIL"
    print(f"{status} — {report['passed_tests']}/{report['executed_tests']} tests passed. Report saved to {output}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

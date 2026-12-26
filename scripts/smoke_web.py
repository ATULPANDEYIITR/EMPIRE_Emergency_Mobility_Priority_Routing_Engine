"""End-to-end smoke test for a running EMPIRE web container."""

from __future__ import annotations

import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SCENARIO = {
    "nodes": ["Origin", "Junction", "Destination"],
    "roads": [
        {"id": "R-1", "source": "Origin", "target": "Junction", "travel_time_minutes": 2},
        {"id": "R-2", "source": "Junction", "target": "Destination", "travel_time_minutes": 4},
    ],
    "requests": [
        {
            "id": "SMOKE-001",
            "origin": "Origin",
            "destination": "Destination",
            "vehicle_type": "ambulance",
            "emergency_level": 5,
        }
    ],
}


def call(url: str, token: str, method: str = "GET", payload: dict | None = None):
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, headers=headers, method=method)
    with urlopen(request, timeout=5) as response:
        content = response.read()
        return response.status, json.loads(content) if content else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--token", required=True)
    args = parser.parse_args()

    base = args.url.rstrip("/")
    with urlopen(f"{base}/", timeout=5) as response:
        assert response.status == 200 and b"EMPIRE" in response.read()
    call(f"{base}/api/v1/readyz", args.token)
    status, created = call(
        f"{base}/api/v1/scenarios",
        args.token,
        "POST",
        {"name": "Container smoke scenario", "scenario": SCENARIO},
    )
    assert status == 201 and created["id"]
    _, result = call(
        f"{base}/api/v1/scenarios/{created['id']}/plan", args.token, "POST"
    )
    assert result["summary"] == {"total": 1, "planned": 1, "unroutable": 0}
    assert result["plans"][0]["estimated_travel_time_minutes"] == 6.0
    try:
        request = Request(f"{base}/api/v1/scenarios")
        urlopen(request, timeout=5)
    except HTTPError as error:
        assert error.code == 401
    else:
        raise AssertionError("scenario API accepted a request without the configured token")
    print("EMPIRE web container smoke test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

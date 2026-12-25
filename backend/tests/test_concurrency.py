"""The Today page loads /api/today and /api/tags at the same time."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient


def test_parallel_today_and_tags_reads(client: TestClient) -> None:
    created = client.post(
        "/api/today/items",
        json={"title": "Parallel read", "date": "2026-12-25", "tags": ["work"]},
    )
    assert created.status_code == 201

    def read(path: str) -> int:
        return client.get(path).status_code

    paths = ["/api/today?date=2026-12-25", "/api/tags"] * 8
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(read, paths))

    assert statuses == [200] * len(paths)

async def test_root_and_health_endpoints_report_service_status(client):
    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "healthy"
    assert root.json()["docs_url"] == "/docs"
    assert root.headers["x-content-type-options"] == "nosniff"
    assert root.headers["x-frame-options"] == "DENY"
    assert root.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert root.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=(), payment=()"
    assert root.headers["cross-origin-opener-policy"] == "same-origin"

    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

async def test_root_and_health_endpoints_report_service_status(client):
    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["status"] == "healthy"
    assert root.json()["docs_url"] == "/docs"

    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

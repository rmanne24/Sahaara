"""The demonstration reset runs last because it rebuilds every seeded record."""


def test_demo_reset_restores_state(client, senior_headers):
    before = client.get("/api/claims", headers=senior_headers).json()["claims"]
    assert len(before) >= 1

    reset = client.post("/api/demo/reset")
    assert reset.status_code == 200
    body = reset.json()
    assert body["reset"] is True
    assert body["claim"]["reference"] == "SAH-2026-0042"
    assert body["senior"]["email"] == "lakshmi.devi@example.com"
    assert body["caregiver"]["email"] == "ananya.rao@example.com"
    assert body["documents"] == 7

    login = client.post("/api/auth/demo-login", json={"role": "senior"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    claims = client.get("/api/claims", headers=headers).json()["claims"]
    assert len(claims) == 1
    assert claims[0]["readiness"]["stage"] == 2
    assert claims[0]["document_count"] == 7
    assert claims[0]["next_action"]["code"] == "conflicting_admission_dates"

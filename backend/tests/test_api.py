from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_check():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "andaaz-se-api"}


def test_presign_upload_validation_rejects_bad_type():
    resp = client.post(
        "/api/uploads/presign",
        json={"filename": "notes.txt", "content_type": "text/plain"},
    )
    assert resp.status_code == 400
    assert "Unsupported content_type" in resp.json()["detail"]


def test_presign_upload_validation_rejects_oversized_file():
    resp = client.post(
        "/api/uploads/presign",
        json={
            "filename": "huge.mp4",
            "content_type": "video/mp4",
            "file_size_bytes": 500 * 1024 * 1024,
        },
    )
    assert resp.status_code == 400
    assert "exceeds maximum limit" in resp.json()["detail"]


def test_presign_upload_validation_rejects_path_traversal_filename():
    resp = client.post(
        "/api/uploads/presign",
        json={"filename": "../secret.mp4", "content_type": "video/mp4"},
    )
    assert resp.status_code == 422


def test_full_recipe_lifecycle_and_crud():
    # 1. Create upload
    presign_resp = client.post(
        "/api/uploads/presign",
        json={"filename": "halwa.mp4", "content_type": "video/mp4"},
    )
    assert presign_resp.status_code == 200
    data = presign_resp.json()
    recipe_id = data["recipe_id"]
    assert data["s3_key"].startswith(f"uploads/{recipe_id}/raw.mp4")

    # 2. Confirm upload completion
    complete_resp = client.post(
        f"/api/uploads/{recipe_id}/complete",
        json={"s3_key": data["s3_key"]},
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "UPLOADED"

    # 3. Start processing (returns 503 in in-memory mode since AWS pipeline is disabled)
    process_resp = client.post(f"/api/recipes/{recipe_id}/process")
    assert process_resp.status_code == 503

    # 4. Check status
    status_resp = client.get(f"/api/recipes/{recipe_id}/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "UPLOADED"

    # 5. Fetch recipe
    get_resp = client.get(f"/api/recipes/{recipe_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["recipe_id"] == recipe_id

    # 6. List recipes
    list_resp = client.get("/api/recipes")
    assert list_resp.status_code == 200
    ids = [r["recipe_id"] for r in list_resp.json()["recipes"]]
    assert recipe_id in ids

    # 7. Delete recipe
    del_resp = client.delete(f"/api/recipes/{recipe_id}")
    assert del_resp.status_code == 204

    # 8. Confirm deleted
    not_found = client.get(f"/api/recipes/{recipe_id}")
    assert not_found.status_code == 404


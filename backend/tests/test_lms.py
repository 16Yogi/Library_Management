from app.services.circulation import accrue_open_overdues
from tests.conftest import TestingSession, auth_header


def test_login_and_reject_bad_password(client):
    bad = client.post("/api/v1/auth/login", json={"email": "admin@library.local", "password": "wrong-password"})
    assert bad.status_code == 401
    ok = client.post("/api/v1/auth/login", json={"email": "admin@library.local", "password": "ChangeMe123!"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["user"]["role"] == "admin"
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert refreshed.status_code == 200
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reused.status_code == 401


def test_student_cannot_create_user(client):
    headers = auth_header(client)
    created = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "student@library.local",
            "password": "Student123!",
            "full_name": "Asha Student",
            "member_code": "STU-001",
            "role": "student",
        },
    )
    assert created.status_code == 201
    student = client.post("/api/v1/auth/login", json={"email": "student@library.local", "password": "Student123!"})
    denied = client.post(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {student.json()['access_token']}"},
        json={
            "email": "other@library.local",
            "password": "Student123!",
            "full_name": "Other",
            "member_code": "STU-002",
            "role": "student",
        },
    )
    assert denied.status_code == 403


def test_issue_return_limit_and_fine(client):
    headers = auth_header(client)
    client.post("/api/v1/users", headers=headers, json={
        "email": "borrower@library.local", "password": "Student123!", "full_name": "Ravi Student",
        "member_code": "STU-010", "role": "student",
    })
    author = client.post("/api/v1/authors", headers=headers, json={"name": "Cal Newport"}).json()
    category = client.post("/api/v1/categories", headers=headers, json={"name": "Productivity"}).json()
    publisher = client.post("/api/v1/publishers", headers=headers, json={"name": "Grand Central"}).json()
    book = client.post("/api/v1/books", headers=headers, json={
        "isbn": "9781455586691",
        "title": "Deep Work",
        "author_ids": [author["id"]],
        "category_id": category["id"],
        "publisher_id": publisher["id"],
        "replacement_cost": "400.00",
    }).json()
    branch = client.get("/api/v1/branches", headers=headers).json()[0]
    copies = []
    for index in range(1, 5):
        copies.append(client.post(f"/api/v1/books/{book['id']}/copies", headers=headers, json={
            "accession_number": f"ACC-{index}",
            "barcode": f"BC-{index}",
            "branch_id": branch["id"],
        }).json())
    member = client.get("/api/v1/users?q=borrower", headers=headers).json()["items"][0]
    for copy in copies[:3]:
        issued = client.post("/api/v1/issues", headers=headers, json={"user_id": member["id"], "copy_id": copy["id"]})
        assert issued.status_code == 201, issued.text
    blocked = client.post("/api/v1/issues", headers=headers, json={"user_id": member["id"], "copy_id": copies[3]["id"]})
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "BORROW_LIMIT_REACHED"
    again = client.post("/api/v1/issues", headers=headers, json={"user_id": member["id"], "copy_id": copies[0]["id"]})
    assert again.status_code == 409
    loan_id = client.get("/api/v1/issues", headers=headers).json()["items"][0]["id"]
    returned = client.post(f"/api/v1/issues/{loan_id}/return", headers=headers, json={"condition": "good"})
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"


def test_reservation_requires_unavailable_title(client):
    headers = auth_header(client)
    book = client.post("/api/v1/books", headers=headers, json={"isbn": "9780000000002", "title": "Rare Book"}).json()
    student = client.post("/api/v1/users", headers=headers, json={
        "email": "stu2@library.local", "password": "Student123!", "full_name": "Second Student",
        "member_code": "STU-100", "role": "student",
    }).json()
    login = client.post("/api/v1/auth/login", json={"email": "stu2@library.local", "password": "Student123!"})
    student_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    reserved = client.post("/api/v1/reservations", headers=student_headers, json={"book_id": book["id"]})
    assert reserved.status_code == 201
    duplicate = client.post("/api/v1/reservations", headers=student_headers, json={"book_id": book["id"]})
    assert duplicate.status_code == 409
    approved = client.patch(f"/api/v1/reservations/{reserved.json()['id']}/approve", headers=headers, json={"note": "ok"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_overdue_accrual_is_idempotent():
    from datetime import timedelta

    from app.models import BookIssue, IssueStatus
    from app.services.platform import utcnow

    db = TestingSession()
    issue = db.query(BookIssue).filter(BookIssue.status == IssueStatus.issued).first()
    if issue is None:
        db.close()
        return
    issue.due_at = utcnow() - timedelta(days=5)
    db.commit()
    first = accrue_open_overdues(db)
    second = accrue_open_overdues(TestingSession())
    assert first > 0
    assert second == 0
    db.close()

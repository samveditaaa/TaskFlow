"""TaskFlow API integration tests."""
import tempfile
import unittest
from pathlib import Path
from app import app, init_db

class TaskFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        app.config.update(TESTING=True, DATABASE=str(Path(self.temp.name)/"test.db"), SECRET_KEY="testing-only", SESSION_COOKIE_SECURE=False)
        init_db()
        self.a = app.test_client()
        self.b = app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def signup(self, client, email):
        response = client.post("/api/register", json={"email": email, "password": "test-password-123"})
        self.assertEqual(response.status_code, 201)
        return {"X-CSRF-Token": response.json["csrf"]}

    def test_authentication_and_csrf(self):
        self.assertEqual(self.a.get("/api/tasks").status_code, 401)
        headers = self.signup(self.a, "first@example.com")
        self.assertEqual(self.a.post("/api/projects", json={"name":"X"}).status_code, 403)
        self.assertEqual(self.a.post("/api/projects", json={"name":"X"}, headers=headers).status_code, 201)
        self.assertEqual(self.a.get("/api/me").json["email"], "first@example.com")
        self.assertEqual(self.a.post("/api/logout", json={}, headers=headers).status_code, 200)
        self.assertEqual(self.a.get("/api/projects").status_code, 401)
        self.assertEqual(self.a.post("/api/login", json={"email":"first@example.com", "password":"wrong"}).status_code, 401)

    def test_task_lifecycle(self):
        h = self.signup(self.a, "owner@example.com")
        pid = self.a.post("/api/projects", json={"name":"Build"}, headers=h).json["id"]
        task = {"title":"Create tests","project_id":pid,"priority":"High","status":"Pending","due":"2027-01-20"}
        result = self.a.post("/api/tasks", json=task, headers=h)
        self.assertEqual(result.status_code, 201)
        tid = result.json["id"]
        self.assertEqual(self.a.get("/api/summary").json["total"], 1)
        task["status"] = "Completed"
        self.assertEqual(self.a.put("/api/tasks/"+str(tid),json=task,headers=h).status_code,200)
        self.assertEqual(self.a.get("/api/summary").json["completion_rate"],100)
        self.assertEqual(self.a.delete("/api/tasks/"+str(tid),json={},headers=h).status_code,200)
        self.assertEqual(self.a.delete("/api/projects/"+str(pid),json={},headers=h).status_code,200)

    def test_account_isolation(self):
        ha = self.signup(self.a, "a@example.com")
        hb = self.signup(self.b, "b@example.com")
        pid = self.a.post("/api/projects",json={"name":"Private"},headers=ha).json["id"]
        self.assertEqual(self.b.get("/api/projects").json, [])
        self.assertEqual(self.b.put("/api/projects/"+str(pid),json={"name":"Changed"},headers=hb).status_code,404)
        task = {"project_id":pid,"title":"Secret","priority":"Low","status":"Pending","due":""}
        self.assertEqual(self.b.post("/api/tasks",json=task,headers=hb).status_code,404)

if __name__ == "__main__":
    unittest.main()

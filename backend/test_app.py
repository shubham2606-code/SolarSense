import unittest, app, core

class Tests(unittest.TestCase):
    def test_maths(self):
        self.assertEqual(core.power(36, 2), 72)
        self.assertEqual(core.simulate(0)["current"], 0)

    def test_workflow(self):
        app.reset(8); c = app.app.test_client()
        for u in ("ping", "health", "sensors/latest", "sensors/history", "dashboard/overview", "predictions", "reports/csv", "reports/pdf"):
            self.assertEqual(c.get("/api/" + u).status_code, 200, u)
        n = len(app.rows)
        for _ in range(200): app.step(False)
        self.assertEqual(len(app.rows), n + 200)
        self.assertEqual(c.post("/api/settings", json={"weather": "rainy"}).status_code, 200)
        self.assertEqual(c.post("/api/settings", json={"capacity_w": -1}).status_code, 400)
        a = app.alerts[-1]["id"]
        self.assertEqual(c.post(f"/api/alerts/{a}/acknowledge").status_code, 200)

if __name__ == "__main__":
    unittest.main()

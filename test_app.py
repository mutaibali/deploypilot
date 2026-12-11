import unittest

from harness import LocalApp


class DeployPilotTest(unittest.TestCase):
    def test_health_gate_and_idempotent_ready(self):
        with LocalApp() as app:
            name = "test-release"
            deploy = {"action":"deploy","name":name,"gpus":4,"profile":"Bare metal"}
            self.assertEqual(app.request(deploy)[0], 201)
            self.assertEqual(app.request(deploy)[0], 409)
            run = {"action":"reconcile","name":name}
            health = {"action":"health","name":name,"blocked":"yes"}
            self.assertEqual(app.request(health)[0], 200)
            for _ in range(3):
                self.assertEqual(app.request(run)[0], 200)
            self.assertEqual(app.request(run)[0], 409)
            health["blocked"] = "no"
            self.assertEqual(app.request(health)[0], 200)
            self.assertEqual(app.request(run)[0], 200)
            self.assertEqual(app.request(run)[1]["message"], "Deployment already ready")
            self.assertEqual(dict(app.request()[1]["metrics"])["Ready"], 2)

    def test_dashboard(self):
        with LocalApp() as app:
            self.assertIn(b"DeployPilot", app.request(path="/")[1])
            self.assertEqual(app.request({"action":"reconcile","name":"missing"})[0], 404)

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class RenderTests(unittest.TestCase):
    def test_templates_render_runtime_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            variables = {
                "pjm_backend_image": "ghcr.io/example/backend:v1",
                "pjm_frontend_image": "ghcr.io/example/frontend:v2",
                "pjm_database_url": "postgresql+psycopg://user:p%40ss$word@postgres/print_job_manager",
                "pjm_api_base_url": "https://api.example.com",
                "pjm_frontend_origin": "https://print.example.com",
            }
            play = [{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars_files": [str(ROOT / "defaults/main.yml")],
                "vars": variables,
                "tasks": [{"ansible.builtin.template": {
                    "src": str(ROOT / "templates" / template),
                    "dest": str(path / output),
                }} for template, output in [
                    ("docker-compose.yml.j2", "compose.yml"),
                    ("runtime-config.json.j2", "config.json"),
                    ("print-job-manager.service.j2", "service"),
                ]],
            }]
            playbook = path / "play.yml"
            playbook.write_text(yaml.safe_dump(play))
            subprocess.run(["ansible-playbook", "-i", "localhost,", str(playbook)],
                           check=True, capture_output=True, text=True,
                           env={**os.environ, "ANSIBLE_LOCAL_TEMP": str(path / "ansible")})
            compose = yaml.safe_load((path / "compose.yml").read_text())
            if shutil.which("docker"):
                subprocess.run(["docker", "compose", "-f", str(path / "compose.yml"),
                                "config", "--quiet"], check=True, capture_output=True, text=True)
            backend = compose["services"]["backend"]
            frontend = compose["services"]["frontend"]
            self.assertEqual(backend["image"], variables["pjm_backend_image"])
            self.assertEqual(frontend["image"], variables["pjm_frontend_image"])
            self.assertEqual(backend["environment"]["PRINT_JOB_MANAGER_DATABASE_URL"],
                             variables["pjm_database_url"].replace("$", "$$"))
            self.assertEqual(backend["environment"]["PRINT_JOB_MANAGER_FRONTEND_ORIGIN"], variables["pjm_frontend_origin"])
            self.assertEqual([v["target"] for v in backend["volumes"]], ["/data/artifacts", "/data/derived-assets"])
            self.assertEqual(backend["ports"], ["8000:8000"])
            self.assertEqual(frontend["ports"], ["8080:8080"])
            self.assertTrue(frontend["volumes"][0]["read_only"])
            self.assertEqual(compose["networks"]["homeserver"], {"external": True, "name": "homeautomation"})
            self.assertEqual(json.loads((path / "config.json").read_text()), {"apiBaseUrl": variables["pjm_api_base_url"]})
            unit = (path / "service").read_text()
            self.assertIn("ExecStart=/usr/bin/docker compose up -d --pull always", unit)
            self.assertIn("ExecStop=/usr/bin/docker compose down", unit)
            self.assertIn("WantedBy=multi-user.target", unit)


if __name__ == "__main__":
    unittest.main()

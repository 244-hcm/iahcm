import json
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hcm1.app import serve
from hcm1.config import Config
from hcm1.provider import (
    ImageGenerator,
    OllamaProvider,
    OpenAICompatibleProvider,
)
from hcm1.memory import SessionMemory
from hcm1.auth import AuthStore, AuthError


class HCM1ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = Config(
            host="127.0.0.1",
            port=0,
            auth_required=False,
            cors_origins=("https://244-hcm.github.io",),
        )
        cls.server = serve(cls.config)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, method: str, path: str, body: dict | None = None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if payload else {}
        connection.request(method, path, body=payload, headers=headers)
        response = connection.getresponse()
        data = json.loads(response.read().decode("utf-8"))
        connection.close()
        return response.status, data

    def test_health(self) -> None:
        status, data = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["name"], "HCM-1")
        self.assertEqual(data["version"], "1.7.0")

    def test_cloud_defaults(self) -> None:
        config = Config()
        self.assertEqual(config.host, "0.0.0.0")
        self.assertEqual(config.provider, "llama.cpp")
        self.assertEqual(config.rate_limit_per_minute, 120)

    def test_ready_endpoint(self) -> None:
        status, data = self.request("GET", "/ready")
        self.assertEqual(status, 200)
        self.assertTrue(data["ready"])

    def test_rejects_empty_messages(self) -> None:
        status, data = self.request("POST", "/v1/chat/completions", {"messages": []})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_api_allows_pages_preflight_for_configured_origin_only(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request(
            "OPTIONS",
            "/v1/chat/completions",
            headers={
                "Origin": "https://244-hcm.github.io",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 204)
        self.assertEqual(
            response.getheader("Access-Control-Allow-Origin"),
            "https://244-hcm.github.io",
        )
        connection.close()

        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request(
            "OPTIONS",
            "/v1/chat/completions",
            headers={"Origin": "https://untrusted.example"},
        )
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 403)
        connection.close()

    def test_api_response_includes_cors_for_pages_origin(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request(
            "GET",
            "/health",
            headers={"Origin": "https://244-hcm.github.io"},
        )
        response = connection.getresponse()
        response.read()
        self.assertEqual(response.status, 200)
        self.assertEqual(
            response.getheader("Access-Control-Allow-Origin"),
            "https://244-hcm.github.io",
        )
        connection.close()

    def test_github_pages_frontend_and_workflow_exist(self) -> None:
        repository_root = Path(__file__).resolve().parents[1]
        page = (repository_root / "site" / "index.html").read_text()
        workflow = (repository_root / ".github" / "workflows" / "pages.yml").read_text()
        self.assertIn("https://244-hcm.github.io", page)
        self.assertIn("sessionStorage.setItem(keyKey", page)
        self.assertIn("branches: [main]", workflow)
        self.assertIn("actions/deploy-pages@v4", workflow)
        self.assertTrue((repository_root / "static" / "hcm-ia-logo.png").is_file())

    def test_chat_page_is_executable(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request("GET", "/")
        response = connection.getresponse()
        self.assertEqual(response.getheader("Cache-Control"), "no-store")
        body = response.read().decode("utf-8")
        connection.close()
        self.assertEqual(response.status, 200)
        self.assertIn("HCM-1", body)
        self.assertIn("Hèctor Castillón", body)
        self.assertIn("/static/hcm-ia-logo.png", body)
        self.assertIn('id="logo-particles"', body)
        self.assertIn("logoStage.addEventListener(\"click\",disperseLogo)", body)
        self.assertIn("prefers-reduced-motion: reduce", body)

    def test_logo_asset_is_served(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request("GET", "/static/hcm-ia-logo.png")
        response = connection.getresponse()
        body = response.read()
        connection.close()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "image/png")
        self.assertTrue(body.startswith(b"\x89PNG"))

    def test_pwa_manifest_is_served(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request("GET", "/manifest.webmanifest")
        response = connection.getresponse()
        body = json.loads(response.read().decode("utf-8"))
        connection.close()
        self.assertEqual(response.status, 200)
        self.assertEqual(body["name"], "HCM-1 - HCM por Hèctor")
        self.assertEqual(body["display"], "standalone")

    def test_service_worker_is_served(self) -> None:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request("GET", "/sw.js")
        response = connection.getresponse()
        body = response.read().decode("utf-8")
        connection.close()
        self.assertEqual(response.status, 200)
        self.assertIn("self.addEventListener", body)
        self.assertIn('fetch(event.request, { cache: "no-cache" })', body)
        self.assertEqual(response.getheader("Cache-Control"), "no-cache")

    def test_render_blueprint_deploys_main_commits(self) -> None:
        blueprint = (Path(__file__).resolve().parents[1] / "render.yaml").read_text()
        self.assertIn("branch: main", blueprint)
        self.assertIn("autoDeployTrigger: commit", blueprint)

    @patch("hcm1.provider.urlopen")
    def test_provider_injects_hcm_identity(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"message":{"content":"Hola"}}'

        urlopen.return_value = Response()
        OllamaProvider("http://localhost:11434", "qwen3:14b").chat(
            [{"role": "user", "content": "Quien eres?"}]
        )

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        system = payload["messages"][0]
        self.assertEqual(system["role"], "system")
        self.assertIn("HCM-1", system["content"])
        self.assertIn("Hèctor Castillón", system["content"])
        self.assertIn("extraordinariamente útil", system["content"])

        options = payload["options"]
        self.assertGreaterEqual(options["num_predict"], 1024)
        self.assertGreater(options["top_p"], 0)

    @patch("hcm1.provider.urlopen")
    def test_reasoning_token_limits(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"message":{"content":"ok"}}'

        urlopen.return_value = Response()
        provider = OllamaProvider("http://localhost:11434", "qwen3:14b")
        expected = {"Min": 1_000, "Med": 10_000, "Big": 100_000, "Max": 1_000_000}

        for level, limit in expected.items():
            provider.chat([{"role": "user", "content": "Hola"}], level)
            request = urlopen.call_args.args[0]
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(payload["options"]["num_predict"], limit)

    @patch("hcm1.provider.urlopen")
    def test_provider_activates_coding_mode(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"message":{"content":"def suma(values):\\n    return sum(values)\\n"}}'

        urlopen.return_value = Response()
        OllamaProvider("http://localhost:11434", "qwen3:14b").chat([
            {"role": "user", "content": "Implementa una funcion Python con casos limite"}
        ], "Max")
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        prompts = " ".join(item["content"] for item in payload["messages"])
        self.assertIn("Modo programacion avanzada activado", prompts)
        self.assertIn("casos limite", prompts)

    @patch("hcm1.provider.urlopen")
    def test_provider_streams_events(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def __iter__(self):
                return iter([
                    b'{"message":{"content":"Hola "}}\n',
                    b'{"message":{"content":"HCM-1"}}\n',
                ])

        urlopen.return_value = Response()
        chunks = list(OllamaProvider(
            "http://localhost:11434",
            "qwen3:14b",
        ).stream_chat([{"role": "user", "content": "Hola"}], "Max"))
        self.assertEqual(chunks, ["Hola ", "HCM-1"])


class AuthStoreTests(unittest.TestCase):
    def test_owner_api_key_is_unique_and_revocable(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(
                Path(directory) / "auth.db",
                owner_email="hcm24pro@outlook.com",
            )
            owner = auth.register(
                "hcm24pro@outlook.com",
                "contraseña_segura_2027",
            )
            created = auth.create_api_key(owner, "HCM-1 production")
            self.assertTrue(created["key"].startswith("hcm1_"))
            validated = auth.validate_api_key(created["key"])
            self.assertTrue(validated["owner"])
            keys = auth.list_api_keys(owner)
            self.assertEqual(len(keys), 1)
            self.assertTrue(auth.revoke_api_key(owner, created["id"]))
            self.assertIsNone(auth.validate_api_key(created["key"]))

    def test_member_can_create_and_revoke_api_key(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(Path(directory) / "auth.db")
            member = auth.register("miembro", "contraseña_segura_2027")
            created = auth.create_api_key(member, "mi clave")
            self.assertTrue(created["key"].startswith("hcm1_"))
            validated = auth.validate_api_key(created["key"])
            self.assertFalse(validated["owner"])
            self.assertTrue(auth.revoke_api_key(member, created["id"]))

    def test_admin_names_are_reserved(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(Path(directory) / "auth.db")
            with self.assertRaises(AuthError):
                auth.register("admin", "contraseña_segura_2027")
            with self.assertRaises(AuthError):
                auth.register("owner", "contraseña_segura_2027")

    def test_register_login_revoke(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(Path(directory) / "auth.db", cookie_days=7)
            user = auth.register("hector", "contraseña_segura_2027")
            authenticated = auth.authenticate("hector", "contraseña_segura_2027")
            self.assertEqual(user["username"], authenticated["username"])
            token, _ = auth.create_token(user["id"])
            self.assertIsNotNone(auth.validate_token(token))
            auth.revoke_token(token)
            self.assertIsNone(auth.validate_token(token))

    def test_password_too_short(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(Path(directory) / "auth.db")
            with self.assertRaises(AuthError):
                auth.register("hector", "123")

    def test_owner_email_is_recognized_as_dad_owner(self) -> None:
        with TemporaryDirectory() as directory:
            auth = AuthStore(
                Path(directory) / "auth.db",
                owner_email="hcm24pro@outlook.com",
                owner_name="Hèctor Castillón",
                owner_nickname="papá",
            )
            owner = auth.register(
                "hcm24pro@outlook.com",
                "contraseña_segura_2027",
            )
            self.assertTrue(owner["owner"])
            self.assertEqual(owner["role"], "owner")
            authenticated = auth.authenticate(
                "hcm24pro@outlook.com",
                "contraseña_segura_2027",
            )
            self.assertEqual(authenticated["role"], "owner")

    def test_owner_identity_prompt_mentions_dad(self) -> None:
        provider = OllamaProvider(
            "http://localhost:11434",
            "qwen3:14b",
            owner_name="Hèctor Castillón",
            owner_nickname="papá",
        )
        prompt = provider.owner_prompt()
        self.assertIn("Owner", prompt)
        self.assertIn("hcm24pro@outlook.com", prompt)
        self.assertIn("papá", prompt)

    def test_characterizations_are_available(self) -> None:
        provider = OllamaProvider("http://localhost:11434", "qwen3:14b")
        self.assertEqual(
            set(provider.CHARACTERIZATIONS),
            {"Gracioso", "Formal", "Serio", "Codigo"},
        )
        humorous = provider.CHARACTERIZATIONS["Gracioso"]
        self.assertIn("emojis", humorous)
        self.assertIn("Copilot", humorous)

    def test_conversational_excellence_prompt_is_available(self) -> None:
        provider = OllamaProvider("http://localhost:11434", "qwen3:14b")
        prompt = provider.CONVERSATION_PROMPT
        self.assertIn("empatía", prompt)
        self.assertIn("claridad", prompt)
        self.assertIn("no repitas", prompt.lower())

    def test_competitive_prompt_is_measured_not_claimed(self) -> None:
        provider = OllamaProvider("http://localhost:11434", "qwen3:14b")
        prompt = provider.COMPETITIVE_PROMPT
        self.assertIn("Gemini", prompt)
        self.assertIn("No afirmes superioridad", prompt)

    @patch("hcm1.provider.urlopen")
    def test_codigo_uses_unlimited_generation(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"message":{"content":"codigo"}}'

        urlopen.return_value = Response()
        provider = OllamaProvider("http://localhost:11434", "qwen3:14b")
        provider.chat(
            [{"role": "user", "content": "Implementa un proyecto completo"}],
            "Max",
            "Codigo",
        )
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["options"]["num_predict"], -1)
        self.assertEqual(payload["options"]["num_ctx"], 131072)
        self.assertEqual(payload["model"], "qwen3-coder:30b")
        prompts = " ".join(item["content"] for item in payload["messages"])
        self.assertIn("No uses un limite artificial", prompts)
        self.assertIn("una sola palabra", prompts)


class ImageGeneratorTests(unittest.TestCase):
    def test_safe_prompt_is_allowed(self) -> None:
        safe, error = ImageGenerator.is_safe_prompt(
            "Un paisaje fantastico con montañas y dragones"
        )
        self.assertTrue(safe)
        self.assertEqual(error, "")

    def test_explicit_prompt_is_blocked(self) -> None:
        safe, error = ImageGenerator.is_safe_prompt(
            "imagen de desnudo"
        )
        self.assertFalse(safe)
        self.assertIn("explicito", error)

    @patch("hcm1.provider.urlopen")
    def test_image_generation_uses_api(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "data": [{"b64_json": "aW1hZ2Vu"}]
                }).encode("utf-8")

        urlopen.return_value = Response()
        generator = ImageGenerator("http://localhost:8080")
        result = generator.generate("Un castillo al atardecer")
        self.assertEqual(result["b64_json"], "aW1hZ2Vu")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8080/v1/images/generations")

    @patch("hcm1.provider.urlopen")
    def test_image_generation_accepts_api_base_ending_in_v1(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"data":[{"b64_json":"aW1hZ2Vu"}]}'

        urlopen.return_value = Response()
        ImageGenerator("https://model.example/v1/").generate("Un paisaje")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://model.example/v1/images/generations")


class OpenAICompatibleProviderTests(unittest.TestCase):
    @patch("hcm1.provider.urlopen")
    def test_chat_uses_openai_compatible_endpoint(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "choices": [{"message": {"content": "Hola desde la web"}}]
                }).encode("utf-8")

        urlopen.return_value = Response()
        provider = OpenAICompatibleProvider(
            "http://localhost:8080",
            "qwen3:14b",
        )
        answer = provider.chat(
            [{"role": "user", "content": "Hola"}],
            "Med",
            "Formal",
        )
        self.assertEqual(answer, "Hola desde la web")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8080/v1/chat/completions")
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "qwen3:14b")
        self.assertEqual(payload["n_ctx"], 65536)

    def test_chat_accepts_api_base_ending_in_v1(self) -> None:
        provider = OpenAICompatibleProvider(
            "https://model.example/v1/",
            "qwen3:14b",
        )
        request = provider._request(
            [{"role": "user", "content": "Hola"}],
            "Med",
            "Formal",
            False,
        )
        self.assertEqual(request.full_url, "https://model.example/v1/chat/completions")

    @patch("hcm1.provider.urlopen")
    def test_code_uses_coder_model_without_artificial_limit(self, urlopen) -> None:
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "choices": [{"message": {"content": "Proyecto completo"}}]
                }).encode("utf-8")

        urlopen.return_value = Response()
        provider = OpenAICompatibleProvider(
            "http://localhost:8080",
            "qwen3:14b",
        )
        provider.chat(
            [{"role": "user", "content": "Crea un proyecto Minecraft"}],
            "Max",
            "Codigo",
        )
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "qwen3-coder:30b")
        self.assertEqual(payload["n_predict"], -1)
        self.assertEqual(payload["n_ctx"], 131072)
        self.assertNotIn("max_tokens", payload)


class SessionMemoryTests(unittest.TestCase):
    def test_persistent_history_and_delete(self) -> None:
        with TemporaryDirectory() as directory:
            database = Path(directory) / "memory.db"
            memory = SessionMemory(database)
            memory.save_user_and_assistant(
                "session-test",
                "Mi nombre es Hector",
                "Perfecto, lo recordare",
            )
            history = memory.history("session-test")
            self.assertEqual(history[0]["content"], "Mi nombre es Hector")
            self.assertEqual(history[1]["role"], "assistant")
            sessions = memory.list_sessions()
            self.assertEqual(len(sessions), 1)
            memory.delete_session("session-test")
            self.assertEqual(memory.history("session-test"), [])


if __name__ == "__main__":
    unittest.main()

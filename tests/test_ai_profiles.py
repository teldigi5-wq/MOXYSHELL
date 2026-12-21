import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway, ai_profiles, doctor


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "profiles"
        self.store = ai_profiles.ProfileStore(self.root)
        self.profile = ai_profiles.AIProfile("qwen:4b", api_key_env="MOXY_KEY")

    def test_constructor_no_side_effects(self):
        self.assertEqual(self.store.names(), ())
        self.assertFalse(self.root.exists())

    def test_create_read_remove_and_no_key_storage(self):
        with patch.dict(os.environ, {"MOXY_KEY": "never-store-this"}):
            self.store.add("local", self.profile)
        self.assertEqual(self.store.get("local"), self.profile)
        self.assertEqual(self.store.names(), ("local",))
        self.assertNotIn("never-store-this", (self.root / "profile-local.json").read_text())
        self.store.remove("local")
        self.assertEqual(self.store.names(), ())

    def test_duplicate_does_not_overwrite(self):
        self.store.add("local", self.profile)
        with self.assertRaises(ai_profiles.ProfileError):
            self.store.add("local", ai_profiles.AIProfile("other"))
        self.assertEqual(self.store.get("local"), self.profile)

    def test_names_reject_traversal_and_case_variants(self):
        for name in ("../outside", "a/b", "a\\b", "A", "", "x.json", "a:foo"):
            with self.subTest(name=name), self.assertRaises(ai_profiles.ProfileError):
                self.store.add(name, self.profile)
        self.assertFalse(self.root.exists())

    def test_invalid_profiles(self):
        for options in ({"model": "x\x1b"}, {"base_url": "http://example.com/v1"},
                        {"base_url": "https://user:key@example.com/v1"},
                        {"api_key_env": "key-value"}, {"api_key_env": ""}):
            values = {"model": "valid"}
            values.update(options)
            with self.subTest(options=options), self.assertRaises(ai_gateway.AIError):
                ai_profiles.AIProfile(**values)

    def test_invalid_and_oversized_files(self):
        self.store.add("local", self.profile)
        path = self.root / "profile-local.json"
        for content in (b"{" , b"x" * (ai_profiles.MAX_PROFILE_BYTES + 1),
                        json.dumps({"version": 2, "model": "m", "base_url": "https://example.com", "api_key_env": None}).encode()):
            path.write_bytes(content)
            with self.assertRaises(ai_profiles.ProfileError):
                self.store.get("local")

    def test_cli_profile_management_offline(self):
        with patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(ai_gateway, "_request_json") as request, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai-profile", "add", "local", "--model", "qwen:4b"]), 0)
            self.assertEqual(cli.main(["ai-profile", "list"]), 0)
            self.assertEqual(cli.main(["ai-profile", "show", "local"]), 0)
            self.assertEqual(cli.main(["ai-profile", "remove", "local"]), 0)
        request.assert_not_called()
        self.assertIn("qwen:4b", output.getvalue())
        self.assertIn("local", output.getvalue())

    def test_cli_chat_uses_explicit_profile(self):
        self.store.add("local", self.profile)
        with patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(ai_gateway, "chat_response", return_value=ai_gateway.ChatResult("ok")) as chat, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ai", "--profile", "local", "--max-tokens", "4096", "hello"]), 0)
        chat.assert_called_once_with("qwen:4b", "hello", max_tokens=4096,
                                     base_url=self.profile.base_url, api_key_env="MOXY_KEY", timeout=30)

    def test_cli_discovery_uses_profile_and_no_chat(self):
        self.store.add("local", self.profile)
        with patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(ai_gateway, "list_models", return_value=("qwen:4b",)) as models, \
                redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ai-models", "--profile", "local"]), 0)
        models.assert_called_once_with(base_url=self.profile.base_url, api_key_env="MOXY_KEY", timeout=30)

    def test_cli_mixed_profile_and_endpoint_rejected(self):
        with patch.object(ai_gateway, "_request_json") as network, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                cli.main(["ai", "--profile", "local", "--base-url", "https://other.example/v1", "hi"])
        self.assertEqual(error.exception.code, 2)
        network.assert_not_called()

    def test_missing_profile_does_not_connect(self):
        with patch.object(ai_profiles, "ProfileStore", return_value=self.store), \
                patch.object(ai_gateway, "_request_json") as network, redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ai", "--profile", "missing", "hi"]), 1)
        network.assert_not_called()

    def test_direct_chat_does_not_load_profiles(self):
        with patch.object(ai_profiles, "ProfileStore") as store, \
                patch.object(ai_gateway, "chat_response", return_value=ai_gateway.ChatResult("ok")), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ai", "--model", "model", "hello"]), 0)
        store.assert_not_called()


class DoctorTests(unittest.TestCase):
    def test_offline_report(self):
        with patch.object(ai_gateway, "_request_json") as network, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["doctor"]), 0)
        network.assert_not_called()
        self.assertIn("Process peak RAM", output.getvalue())
        self.assertIn("Not checked", output.getvalue())
        self.assertIn("not idle usage benchmarks", output.getvalue())

    def test_hidden_host_and_unavailable_memory(self):
        with patch.dict(os.environ, {"MOXYSHELL_HIDE_HOST_INFO": "1"}), \
                patch.object(doctor, "peak_memory_bytes", return_value=None), \
                patch.object(doctor.HostInfo, "detect") as detect:
            output = doctor.report()
        detect.assert_not_called()
        self.assertIn("Host details hidden", output)
        self.assertIn("Unknown", output)

    def test_peak_memory_probe(self):
        value = doctor.peak_memory_bytes()
        self.assertTrue(value is None or value > 0)

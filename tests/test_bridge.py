from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from eaglermate.bridge import EaglerMateBridgeServer


class BridgeServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.events: list[dict] = []
        self.statuses: list[str] = []
        self.bridge = EaglerMateBridgeServer(
            on_chat=self.events.append,
            on_status=self.statuses.append,
        )
        self.bridge.start()
        self.base = self.bridge.origin

    def tearDown(self) -> None:
        self.bridge.stop()

    def get_json(self, path: str) -> dict:
        with urllib.request.urlopen(self.base + path, timeout=3) as response:
            return json.loads(response.read().decode("utf-8"))

    def post_json(self, path: str, payload: dict) -> dict:
        request = urllib.request.Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            return json.loads(response.read().decode("utf-8"))

    def test_health_requires_session_token(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(self.base + "/bridge/health", timeout=3)
        self.assertEqual(error.exception.code, 403)
        data = self.get_json("/bridge/health?token=" + self.bridge.token)
        self.assertTrue(data["ok"])
        self.assertEqual(data["protocol"], 1)

    def test_chat_commands_are_queued_for_the_client(self) -> None:
        self.bridge.send_chat("Teste do EaglerMate")
        data = self.get_json("/bridge/poll?token=" + self.bridge.token)
        self.assertEqual(len(data["commands"]), 1)
        self.assertEqual(data["commands"][0]["type"], "chat")
        self.assertEqual(data["commands"][0]["message"], "Teste do EaglerMate")
        self.assertEqual(self.get_json("/bridge/poll?token=" + self.bridge.token)["commands"], [])

    def test_world_event_updates_state_and_notifies_once(self) -> None:
        path = "/bridge/event?token=" + self.bridge.token
        state = {"connected": True, "player": {"x": 4, "y": 70, "z": -2}}
        self.post_json(path, {"kind": "world", "state": state})
        self.post_json(path, {"kind": "world", "state": state})
        self.assertEqual(self.bridge.get_world_state(), state)
        self.assertEqual(self.statuses.count("EaglerMate entrou no mundo."), 1)

    def test_profile_event_reports_automatic_setup(self) -> None:
        path = "/bridge/event?token=" + self.bridge.token
        result = self.post_json(path, {"kind": "profile", "name": "EaglerMate"})
        self.assertTrue(result["ok"])
        self.assertIn("Perfil local EaglerMate configurado automaticamente.", self.statuses)

    def test_join_failure_event_reports_a_clear_status(self) -> None:
        path = "/bridge/event?token=" + self.bridge.token
        self.post_json(
            path,
            {
                "kind": "join_failed",
                "message": "O relay não encontrou o Shared World.",
            },
        )
        self.assertIn(
            "Falha ao conectar ao Shared World: O relay não encontrou o Shared World.",
            self.statuses,
        )

    def test_chat_event_reaches_callback(self) -> None:
        path = "/bridge/event?token=" + self.bridge.token
        message = "Player: @EaglerMate oi"
        self.post_json(path, {"kind": "chat", "message": message})
        self.assertEqual(len(self.events), 1)
        self.assertEqual(self.events[0]["message"], message)

    def test_own_chat_is_not_echoed_back(self) -> None:
        path = "/bridge/event?token=" + self.bridge.token
        self.bridge.send_chat("EaglerMate online")
        result = self.post_json(
            path,
            {"kind": "chat", "message": "<EaglerMate> EaglerMate online"},
        )
        self.assertTrue(result.get("ignored"))
        self.assertEqual(self.events, [])


if __name__ == "__main__":
    unittest.main()

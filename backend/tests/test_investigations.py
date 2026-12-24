"""Tests des routes d'enquête, sans base ni agents. Depuis le dossier fin-swarm :

python -m unittest discover -s backend/tests -t backend
"""
import threading
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import investigations
from app.main import app


class TransactionNotFoundError(Exception):
    """Même nom que l'exception des agents."""


class FakeGraph:
    def __init__(self, error=None):
        self.error = error
        self.finish = threading.Event()

    def stream(self, state, stream_mode):
        if self.error:
            raise self.error
        yield {"initialize": {"investigation_id": f"id-{state['target_tx_id']}"}}
        self.finish.wait(5)


class InvestigateTests(unittest.TestCase):
    def post(self, graph, tx_id=1):
        with patch.object(investigations, "_load_graph", return_value=graph):
            return TestClient(app).post("/api/investigate", json={"txId": tx_id})

    def test_returns_the_id_before_the_end_and_limits_parallel_runs(self):
        graph = FakeGraph()
        try:
            for tx_id in range(1, investigations.MAX_RUNNING + 1):
                response = self.post(graph, tx_id)
                self.assertEqual((response.status_code, response.json()),
                                 (202, {"investigationId": f"id-{tx_id}"}))
            self.assertEqual(self.post(graph).status_code, 429)
        finally:
            graph.finish.set()
        # Une place se libère à la fin de chaque enquête.
        for _ in range(investigations.MAX_RUNNING):
            self.assertTrue(investigations._slots.acquire(timeout=5))
        for _ in range(investigations.MAX_RUNNING):
            investigations._slots.release()

    def test_errors_before_the_start(self):
        self.assertEqual(self.post(FakeGraph(TransactionNotFoundError())).status_code, 404)
        self.assertEqual(self.post(FakeGraph(RuntimeError("secret"))).status_code, 503)
        self.assertNotIn("secret", self.post(FakeGraph(RuntimeError("secret"))).text)

    def test_invalid_number(self):
        self.assertEqual(self.post(FakeGraph(), tx_id=0).status_code, 422)


if __name__ == "__main__":
    unittest.main()

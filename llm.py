"""Thin Ollama client for THE DINNER PARTY.

One job: given a persona system prompt and a scene prompt, return
{"action": <id>, "line": <dialogue>} or None. Any failure -- server down,
bad JSON, hallucinated action id -- returns None and the engine falls
back to canned lines, so the game always runs.
"""

import json
import urllib.error
import urllib.request

OLLAMA_URL = "http://localhost:11434"


class LLM:
    def __init__(self, model="llama3:latest", url=OLLAMA_URL, enabled=True):
        self.model = model
        self.url = url
        self.enabled = enabled
        self.failures = 0

    def check(self):
        """Return (ok, message) about server/model availability."""
        if not self.enabled:
            return False, "LLM disabled (--no-llm): using canned dialogue."
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=3) as r:
                tags = json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError):
            self.enabled = False
            return False, ("Ollama not reachable at %s -- using canned dialogue. "
                           "Start it with: ollama serve" % self.url)
        names = [m.get("name", "") for m in tags.get("models", [])]
        if self.model not in names:
            if names:
                self.model = names[0]
                return True, "Model not found; using '%s' instead." % self.model
            self.enabled = False
            return False, ("No models installed -- using canned dialogue. "
                           "Try: ollama pull llama3")
        return True, "Ollama ready: %s" % self.model

    def chat_json(self, system, user):
        """One JSON-constrained model call. Returns a dict, or None."""
        if not self.enabled:
            return None
        payload = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.9, "num_predict": 150},
        }).encode("utf-8")
        req = urllib.request.Request(
            self.url + "/api/chat", data=payload,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = json.loads(r.read().decode("utf-8"))
            reply = json.loads(body["message"]["content"])
        except (urllib.error.URLError, OSError, ValueError, KeyError):
            self.failures += 1
            if self.failures >= 3:
                self.enabled = False  # stop hammering a dead server
            return None
        return reply if isinstance(reply, dict) else None

    @staticmethod
    def clean_line(line):
        """One spoken line only; small models sometimes monologue."""
        line = " ".join(str(line).split())
        if len(line) > 200:
            cut = line[:200]
            for stop in (". ", "! ", "? "):
                idx = cut.rfind(stop)
                if idx > 40:
                    cut = cut[:idx + 1]
                    break
            else:
                cut = cut[:cut.rfind(" ")] + "..."
            line = cut
        return line

    def npc_turn(self, system, user, valid_actions):
        """One menu-based character turn. Returns dict with action+line, or None."""
        reply = self.chat_json(system, user)
        if reply is None:
            return None
        action = str(reply.get("action", "")).strip().upper()
        line = str(reply.get("line", "")).strip()
        if action not in valid_actions or not line:
            return None
        return {"action": action, "line": self.clean_line(line)}

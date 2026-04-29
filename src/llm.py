from collections.abc import Iterator

from ollama import Client

DEFAULT_MODEL = "gemma4:e2b"
SYSTEM = (
    "You are a concise voice assistant. Keep replies under three sentences "
    "unless the user explicitly asks for detail. Your output is spoken aloud, "
    "so avoid markdown, bullet lists, code blocks, and emoji."
)
MAX_TURNS = 12


def list_installed_models() -> list[str]:
    resp = Client().list()
    out = []
    for m in resp.get("models", []):
        name = m.get("model") or m.get("name")
        if name:
            out.append(name)
    return sorted(out)


class LLM:
    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        self.model = model
        self.client = Client()
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM}]

    def stream_reply(self, user_text: str) -> Iterator[str]:
        self.messages.append({"role": "user", "content": user_text})
        parts: list[str] = []
        for chunk in self.client.chat(
            model=self.model, messages=self.messages, stream=True
        ):
            tok = chunk["message"]["content"]
            parts.append(tok)
            yield tok
        self.messages.append({"role": "assistant", "content": "".join(parts)})
        if len(self.messages) > 1 + MAX_TURNS:
            self.messages = [self.messages[0]] + self.messages[-MAX_TURNS:]

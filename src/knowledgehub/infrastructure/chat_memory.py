"""Process-local, bounded conversation memory for the RAG chat endpoint."""
from collections import OrderedDict
from threading import RLock


class InMemoryChatHistory:
    """Keep recent user/assistant turns isolated by authenticated user and session."""

    def __init__(self, *, max_sessions: int = 512, max_messages: int = 20):
        self.max_sessions = max_sessions
        self.max_messages = max_messages
        self._histories: OrderedDict[tuple[str, str, str], list[dict[str, str]]] = OrderedDict()
        self._lock = RLock()

    def get(self, user_id: str, role: str, session_id: str) -> list[dict[str, str]]:
        key = (user_id, role, session_id)
        with self._lock:
            history = self._histories.get(key, [])
            if key in self._histories:
                self._histories.move_to_end(key)
            return [message.copy() for message in history]

    def add_exchange(
        self, user_id: str, role: str, session_id: str, question: str, answer: str
    ) -> None:
        key = (user_id, role, session_id)
        with self._lock:
            history = self._histories.setdefault(key, [])
            history.extend(
                [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": answer},
                ]
            )
            del history[:-self.max_messages]
            self._histories.move_to_end(key)
            while len(self._histories) > self.max_sessions:
                self._histories.popitem(last=False)

    def clear(self, user_id: str, role: str, session_id: str) -> None:
        with self._lock:
            self._histories.pop((user_id, role, session_id), None)


chat_history = InMemoryChatHistory()

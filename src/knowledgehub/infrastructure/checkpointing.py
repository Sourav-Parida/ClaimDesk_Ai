"""Context-managed SQLite checkpoint saver for LangGraph."""
from contextlib import contextmanager
import os
from pathlib import Path
from knowledgehub.config.settings import get_settings


@contextmanager
def sqlite_checkpointer(db_path: Path | None = None):
    """Yield a live SqliteSaver and keep its connection open for graph use."""
    # The graph state contains JSON-compatible business data only. Enable the
    # checkpointer's strict msgpack allow-list mode before it is constructed.
    os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
        from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    except ImportError as exc:
        raise RuntimeError(
            "Install langgraph-checkpoint-sqlite to enable durable graph checkpoints"
        ) from exc
    path = db_path or get_settings().sqlite_database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with SqliteSaver.from_conn_string(str(path)) as saver:
        # Explicit strict allow-list remains effective even if another package
        # imported LangGraph before the environment variable was evaluated.
        saver.serde = JsonPlusSerializer(allowed_msgpack_modules=None)
        saver.setup()
        yield saver

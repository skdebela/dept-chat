import threading
import chromadb
from app.config import settings

try:
    from google import genai

    _HAS_GENAI = True
except ImportError:
    _HAS_GENAI = False

try:
    import openai

    _HAS_OPENAI = True
except ImportError:
    _HAS_OPENAI = False


class VectorStore:
    def __init__(self, collection_name: str = "pms_snapshot"):
        self.client = chromadb.PersistentClient(path=settings.vector_db_path)
        self.collection = self.client.get_or_create_collection(name=collection_name)

        if _HAS_GENAI and settings.google_api_key:
            self._embed_with = "gemini"
        elif _HAS_OPENAI and settings.openai_api_key:
            self._embed_with = "openai"
        else:
            raise RuntimeError(
                "No embedding provider configured. Set GOOGLE_API_KEY or OPENAI_API_KEY."
            )

        self._lock = threading.Lock()

    def _doc_to_text(self, doc: dict) -> str:
        parts = []
        if doc.get("type"):
            parts.append(f"TYPE: {doc['type']}")
        if doc.get("name"):
            parts.append(f"NAME: {doc['name']}")
        if doc.get("description"):
            parts.append(f"DESCRIPTION: {doc['description']}")

        for key in (
            "department_name",
            "milestone_name",
            "kpi_name",
            "major_activity_name",
            "task_name",
            "position_name",
            "user_full_name",
            "status",
        ):
            if doc.get(key):
                parts.append(f"{key.upper()}: {doc[key]}")

        extras = {
            k: v
            for k, v in doc.items()
            if k not in ("id", "type", "name", "description")
        }
        if extras:
            extras_text = " | ".join(
                f"{k}:{v}" for k, v in extras.items() if v is not None
            )
            parts.append(extras_text)

        return " \n ".join(parts)

    def _embed_text(self, text: str):
        if self._embed_with == "openai":
            resp = openai.Embedding.create(model="text-embedding-3-small", input=text)
            return resp["data"][0]["embedding"]
        else:  # gemini
            client = genai.Client(api_key=settings.google_api_key)
            resp = client.models.embed_content(
                model="gemini-embedding-001", contents=text
            )
            return list(resp.embeddings[0].values)

    def _flatten_metadata(self, doc: dict) -> dict:
        allowed_types = (str, int, float, bool, type(None))
        flattened = {}
        for k, v in doc.items():
            if isinstance(v, allowed_types):
                flattened[k] = v
            elif isinstance(v, dict):
                for nk, nv in v.items():
                    if isinstance(nv, allowed_types):
                        flattened[f"{k}_{nk}"] = nv
        return flattened

    def add_documents(self, docs: list):
        ids, metadatas, documents_text, embeddings = [], [], [], []

        for doc in docs:
            doc_id = doc["id"]
            ids.append(doc_id)
            metadatas.append(self._flatten_metadata(doc))
            text = self._doc_to_text(doc)
            documents_text.append(text)
            embeddings.append(self._embed_text(text))

        with self._lock:
            self.collection.add(
                ids=ids,
                documents=documents_text,
                metadatas=metadatas,
                embeddings=embeddings,
            )

    def query(self, query: str, n_results: int = 5):
        q_emb = self._embed_text(query)
        results = self.collection.query(query_embeddings=[q_emb], n_results=n_results)
        return results

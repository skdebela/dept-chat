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
        def extract_strings(obj):
            texts = []
            if isinstance(obj, str):
                texts.append(obj)
            elif isinstance(obj, dict):
                for v in obj.values():
                    texts.extend(extract_strings(v))
            elif isinstance(obj, list):
                for item in obj:
                    texts.extend(extract_strings(item))
            return texts

        all_texts = extract_strings(doc)
        return "\n".join(all_texts)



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

    def _flatten_metadata(self, doc: dict, parent_key="") -> dict:
        flat = {}
        for k, v in doc.items():
            key = f"{parent_key}_{k}" if parent_key else k
            if isinstance(v, (str, int, float, bool, type(None))):
                flat[key] = v
            elif isinstance(v, dict):
                flat.update(self._flatten_metadata(v, parent_key=key))
            elif isinstance(v, list):
                # convert list of dicts to JSON string for metadata
                flat[key] = str(v)
        return flat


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

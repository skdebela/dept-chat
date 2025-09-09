import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List
from app.services.vector_store import VectorStore
from app.config import settings

_executor = ThreadPoolExecutor(max_workers=4)

try:
    from google import genai
except ImportError:
    genai = None

try:
    import openai
except ImportError:
    openai = None


class RAG:
    def __init__(self):
        self.vs = VectorStore()
        self.provider = None
        self.llm_module = None

        if settings.openai_api_key and openai:
            self.llm_module = openai
            self.provider = "openai"
        elif settings.google_api_key and genai:
            self.llm_module = genai
            self.provider = "gemini"
        else:
            self.provider = "stub"

    async def _query_vectorstore(self, query: str, n_results: int = 5):
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(_executor, self.vs.query, query, n_results)
        return results

    def _build_prompt(
        self,
        query: str,
        history: List[Dict],
        retrieved_docs: List[Dict],
        documents: List[str],
    ) -> str:
        ctx_parts = []
        for i, (md, doc_text) in enumerate(zip(retrieved_docs, documents)):
            title = md.get("dept_name") or f"{md.get('type', '')}:{md.get('id', '')}"
            ctx_parts.append(
                f"Doc {i + 1} ({md.get('type')} - {title}):\n{doc_text}\nmetadata: "
                f"{ {k: v for k, v in md.items() if k != 'description'} }"
            )
        context_text = "\n\n---\n\n".join(ctx_parts)

        # Build conversation history text
        history_text = ""
        if history:
            history_text = "\n".join([f"{m['role']}: {m['content']}" for m in history])
            history_text += "\n\n"  # Separate history from current context

        # Final prompt
        prompt = (
            "You are an internal company assistant. Use ONLY the context below to answer the user's question. "
            "If the answer is not in the context, say you don't have that information. Be concise.\n\n"
            f"{history_text}"  # Session-level history first
            f"CONTEXT:\n{context_text}\n\n"
            f"QUESTION:\n{query}\n\nANSWER:"
        )
        return prompt

    async def answer(self, query: str, history: List[Dict], n_results: int = 6) -> str:
        results = await self._query_vectorstore(query, n_results)
        metadatas = (results.get("metadatas", [[]])[0] if results.get("metadatas") else [])
        documents = ( results.get("documents", [[]])[0] if results.get("documents") else [])
        prompt = self._build_prompt(query, history, metadatas, documents)

        if self.provider == "openai":
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(_executor, self._call_openai, prompt)
        elif self.provider == "gemini":
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(_executor, self._call_gemini, prompt)
        else:
            return self._call_stub(prompt)

    def _call_openai(self, prompt: str) -> str:
        resp = self.llm_module.ChatCompletion.create(
            model=settings.openai_api_model or "gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
        )
        return resp["choices"][0]["message"]["content"]

    def _call_gemini(self, prompt: str) -> str:
        client = genai.Client(api_key=settings.google_api_key)
        chat = client.chats.create(model=settings.google_model)

        resp = chat.send_message(message=prompt)
        return resp.text if hasattr(resp, "text") else str(resp)

    def _call_stub(self, prompt: str) -> str:
        return (
            "LLM not configured. This is a placeholder response. "
            "Provide OPENAI_API_KEY or GOOGLE_API_KEY for real responses."
        )


rag = RAG()

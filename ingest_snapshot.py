import asyncio
from app.services import snapshot
from app.services.vector_store import VectorStore


async def main():
    print("Fetching PMS snapshot...")
    docs = await snapshot.fetch_pms_snapshot()
    print(f"Fetched {len(docs)} records from PMS. Indexing into vector store...")

    vector_store = VectorStore()
    vector_store.add_documents(docs)
    print("Indexing complete.")
    print(f"collection count: {vector_store.collection.count()}")


if __name__ == "__main__":
    asyncio.run(main())

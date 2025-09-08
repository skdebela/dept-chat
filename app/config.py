from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    pms_db_url: str
    vector_db_path: str = "./vector_db"
    openai_api_key: Optional[str] = None
    openai_api_model: Optional[str] = "gpt-4o-mini"
    # Google Gemini fallback if no OpenAI key provided
    google_api_key: Optional[str] = None
    google_model: Optional[str] = "gemini-2.0-flash"

    class Config:
        env_file = ".env"


settings = Settings()

from dotenv import load_dotenv
load_dotenv()

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    openai_api_key: str
    model: str = ""
    embedding_model: str = ""
    chunk_size: int = 800
    chunk_overlap: int = 100

    class Config:
        env_file = ".env"

settings = Settings()
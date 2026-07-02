from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # SEC verlangt Identifikation – DEINE Daten eintragen!
    sec_user_agent: str = "Your Name your.email@example.com"

    # Vektor-DB
    chroma_dir: str = "./chroma_data"
    embedding_model: str = "all-MiniLM-L6-v2"

    # LLM Provider: "ollama" (lokal) oder "anthropic"
    llm_provider: str = "ollama"

    # Ollama
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    # Anthropic (optional)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"

    class Config:
        env_file = ".env"


settings = Settings()

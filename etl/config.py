"""
config.py — centralised settings loaded from environment variables.
Copy .env.example to .env and fill in your values.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class MongoConfig:
    uri: str
    database: str
    collection: str


@dataclass(frozen=True)
class GroqConfig:
    api_key: str
    model: str
    max_tokens: int
    temperature: float


@dataclass(frozen=True)
class PostgresConfig:
    host: str
    port: int
    database: str
    user: str
    password: str

    @property
    def url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


@dataclass(frozen=True)
class Settings:
    mongo: MongoConfig
    groq: GroqConfig
    postgres: PostgresConfig
    enrich_enabled: bool
    organizations_table: str = "organizations"
    jobs_table: str = "jobs"
    org_text_columns: tuple[str, ...] = ("name",)
    job_text_columns: tuple[str, ...] = ("title",)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def load_config() -> Settings:
    enrich_enabled = _env_bool("ENRICH_ENABLED", default=False)

    if enrich_enabled:
        groq_api_key = os.environ["GROQ_API_KEY"]
    else:
        groq_api_key = os.getenv("GROQ_API_KEY", "")

    mongo = MongoConfig(
        uri=os.environ["MONGO_URI"],
        database=os.environ["MONGO_DB"],
        collection=os.environ["MONGO_COLLECTION"],
    )
    groq = GroqConfig(
        api_key=groq_api_key,
        model=os.getenv("GROQ_MODEL", "llama3-8b-8192"),
        max_tokens=int(os.getenv("GROQ_MAX_TOKENS", "512")),
        temperature=float(os.getenv("GROQ_TEMPERATURE", "0.0")),
    )
    postgres = PostgresConfig(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5432")),
        database=os.environ["PG_DB"],
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
    )

    return Settings(
        mongo=mongo,
        groq=groq,
        postgres=postgres,
        enrich_enabled=enrich_enabled,
        organizations_table=os.getenv("PG_TABLE_ORGANIZATIONS", "organizations"),
        jobs_table=os.getenv("PG_TABLE_JOBS", "jobs"),
    )

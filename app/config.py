from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_path: str = "cache.db"
    cache_ttl_seconds: int = 60
    stale_ttl_seconds: int = 300
    max_cache_entries: int = 1000
    upstream_timeout_seconds: float = 5.0
    max_concurrent_upstream_requests: int = 50
    allowed_hosts: str = "jsonplaceholder.typicode.com"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_host_set(self) -> set[str]:
        return {host.strip().lower() for host in self.allowed_hosts.split(",") if host.strip()}

settings = Settings()

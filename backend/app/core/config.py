
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Bayyinah"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./bayyinah.db"
    domain_collection_enabled: bool = False
    domain_records_connector: str = "google_dns"
    rdap_collection_enabled: bool = False
    cert_spotter_collection_enabled: bool = False
    http_headers_fixture_port: int | None = Field(default=None, ge=1024, le=65535)
    http_headers_authorized_host: str | None = None
    network_evidence_file: str | None = None
    network_evidence_domain: str | None = None
    rdap_records_connector: str = "verisign_rdap"
    fixture_ingestion_enabled: bool = False
    nvd_advisory_collection_enabled: bool = False
    evidence_max_bytes: int = Field(default=256 * 1024, ge=1, le=16 * 1024 * 1024)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

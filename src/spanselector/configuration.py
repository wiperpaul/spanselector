from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file.

    - `schema_name` chooses which loaded schema to use by default.
    - `schema_dir` points to the folder with schema YAML files.
    - `data_path` points to the local dataset used as input.
    """

    schema_name: str = Field(
        default="Customer Support Ticket", description="Default schema name to select"
    )
    schema_dir: Path = Field(
        default=Path(__file__).parent / "schemas",
        description="Folder with schema YAML files",
    )
    data_path: Path = Field(
        default=Path(__file__).parent / "data" / "sample.csv",
        validation_alias=AliasChoices("DATA_PATH", "SAMPLE_CSV"),
        description="Local input file (legacy SAMPLE_CSV is also accepted)",
    )
    host: str = Field(default="127.0.0.1", description="Application bind address")
    port: int = Field(default=8080, ge=1, le=65535, description="Application port")
    reload: bool = Field(default=False, description="Enable NiceGUI development reload")
    show: bool = Field(default=True, description="Open the workbench in the default browser")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()

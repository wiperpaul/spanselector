from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file.

    - `schema_name` chooses which loaded schema to use by default.
    - `schema_dir` points to the folder with schema YAML files.
    - `sample_csv` points to a CSV file used as the sample input.
    """

    schema_name: str = Field(
        default="Customer Support Ticket", description="Default schema name to select"
    )
    schema_dir: Path = Field(
        default=Path(__file__).parent / "schemas",
        description="Folder with schema YAML files",
    )
    sample_csv: Path = Field(
        default=Path(__file__).parent / "data" / "sample.csv",
        description="CSV file for sample input",
    )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()

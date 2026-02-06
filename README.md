# span-annotator

A small interactive tool to select spans from log text and assign them to ASIM-style schema fields. Built with NiceGUI and Pydantic.

Features
- Select spans inside a readable log box and assign them to schema fields
- Supports multiple schemas (ASIM Authentication, ASIM Audit)
- Field-specific highlighting and quick feedback
- Validation via Pydantic for robust assignments

Usage
1. Install dependencies in a virtual environment:

```bash
python -m venv .venv
.\.venv\Scripts\activate
uv pip install -e .
```

2. Run the app:

```bash
python main.py
```

License & Attribution
- This project is independent and not affiliated with the NiceGUI project. It uses NiceGUI (MIT-compatible) — see `pyproject.toml` for dependencies.
- Choose an appropriate license for your repo (e.g., MIT).

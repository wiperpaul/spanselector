# span-annotator

A small NiceGUI app for labeling spans in unstructured text. Select a snippet, assign a field from a schema, and save annotations. Schemas are simple YAML files, and sample data is loaded from CSV/JSONL/TXT.

Workflow:
- You can cycle through events and annotate each one using a selected schema. The field dropdown updates based on the schema, so you can change schema between events.

Persistence... currently does not exist:
- Annotations are stored in-memory per event while the app is running. Use “Save” to persist the current event’s annotations in the session, “Discard” to revert to the last saved state, and event navigation will prompt if there are unsaved changes. There is no file/database persistence yet; restarting the app clears saved annotations.

Using pydantic-settings for management of environment variables such as:

Available settings:
- `SCHEMA_NAME` — Default schema to load on startup
- `SCHEMA_DIR` — Directory with schema YAML files
- `SAMPLE_CSV` — CSV file for sample input data

### Dev Container (VS Code)

1. Install [VS Code](https://code.visualstudio.com/) and the [Dev Containers extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers).

2. Open the project in VS Code, then click the green remote indicator in the bottom-left and select "Reopen in Container".

3. The dev container will build automatically with all dependencies installed.

4. Run the app inside the container:

```bash
python -m spanselector.main
```

### Docker (Standalone)

Build and run the containerized app:

```bash
# Using docker-compose (recommended)
docker-compose up

# Or with plain Docker
docker build -f .devcontainer/Dockerfile -t spanselector .
docker run -p 8080:8080 spanselector
```

### Configuration

For experimenting you can use `.env.example` to `.env` and customize:

```bash
cp .env.example .env
```

## License
This project is released under the MIT License — see the `LICENSE` file for details.

## Attribution
This project is independent and not affiliated with the NiceGUI project. It uses NiceGUI and Pydantic; see `pyproject.toml` for dependency details.

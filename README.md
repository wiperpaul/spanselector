# span-annotator

An interactive UI tool to annotate unstrcutured logs. 

Select spans from log text and assign them to schema fields. Built with NiceGUI and Pydantic. 

Users can Import Data and give Schemas they would like to annotate against.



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

Available settings:
- `SCHEMA_NAME` — Default schema to load on startup
- `SCHEMA_DIR` — Directory with schema YAML files
- `SAMPLE_CSV` — CSV file for sample input data

## License
This project is released under the MIT License — see the `LICENSE` file for details.

## Attribution
This project is independent and not affiliated with the NiceGUI project. It uses NiceGUI and Pydantic; see `pyproject.toml` for dependency details.
# Gesperrte Pakete für Workflows und Build

Jede `.txt` enthält feste Versionen mit SHA256 und wird mit `pip install --require-hashes` benutzt. Neu erzeugen:

```bash
uv pip compile tools/requirements/ruff.in --universal --generate-hashes --python-version 3.12 -o tools/requirements/ruff.txt
uv pip compile pyproject.toml tools/requirements/build.in --extra gui --universal --generate-hashes --python-version 3.12 -o tools/requirements/build.txt
```

`httpx`, `pillow` und `uv` wie `ruff`. `build.txt` legt fest, was ins ausgelieferte Programm kommt (`tools/ci.py`, `install_locked`).

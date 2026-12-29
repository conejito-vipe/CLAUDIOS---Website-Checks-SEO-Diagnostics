# Gesperrte Pakete für Workflows und Build

Jede `.txt` enthält feste Versionen mit SHA256 und wird mit `pip install --require-hashes` benutzt. Neu erzeugen:

```bash
uv pip compile tools/requirements/ruff.in --universal --generate-hashes --python-version 3.12 -o tools/requirements/ruff.txt
uv pip compile pyproject.toml tools/requirements/build.in --extra gui --extra dev --universal --generate-hashes --python-version 3.12 -o tools/requirements/build.txt
```

`httpx`, `pillow` und `uv` wie `ruff`. `build.txt` legt fest, womit das Programm getestet und gebaut wird und was hineinkommt (`tools/ci.py`, `install_locked`; Release-Workflow über `app.toml`, `[release] lock`).

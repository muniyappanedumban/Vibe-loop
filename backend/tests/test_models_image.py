"""Free models on the live server (owner 27 Dec, vibeloop1 -> vibeloop14): the image carries whisper-cli built from a pinned source, the
production compose names the model folder, the speech model and an Ollama service, and the API runs with no model file at all."""
import pathlib, re
import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]


def _compose() -> dict:
    t = (REPO / "deploy/production/docker-compose.yml").read_text()
    for _ in range(2): t = re.sub(r"\$\{([A-Z0-9_]+)(?::-([^{}]*))?(?::[?+][^{}]*)?\}", lambda m: m.group(2) if m.group(2) is not None else m.group(1), t)      # defaults kept, other settings a placeholder (twice: one nested)
    return yaml.safe_load(t)


def test_the_image_builds_whisper_from_a_pinned_source_and_fetches_no_model():
    d = (REPO / "deploy/Dockerfile").read_text()
    assert re.search(r"^ARG WHISPER_TAG=v\d+\.\d+\.\d+$", d, re.M) and re.search(r"^ARG WHISPER_COMMIT=[0-9a-f]{40}$", d, re.M)
    assert 'test "$(git rev-parse HEAD)" = "$WHISPER_COMMIT"' in d, "the tag's commit is checked"
    assert "-DGGML_NATIVE=OFF" in d and "-DBUILD_SHARED_LIBS=OFF" in d      # runs on any host, one file
    assert "COPY --from=whisper /src/build/bin/whisper-cli /usr/local/bin/whisper-cli" in d and " libgomp1 " in d
    steps = "\n".join(l for l in d.splitlines() if not l.lstrip().startswith("#"))      # what the build does, not what the comments explain
    assert not re.search(r"ggml-[a-z.]+\.bin|huggingface\.co|ollama pull|curl |wget ", steps), "no model file by the build"
    assert "/srv/loopvib/models" in d      # the mount point exists in the image


def test_compose_names_the_models_folder_the_speech_model_and_an_ollama_service():
    c = _compose(); api, worker, ollama = c["services"]["api"], c["services"]["worker"], c["services"]["ollama"]
    for env in (api["environment"], worker["environment"]):
        assert env["OLLAMA_URL"] == "http://ollama:11434" and env["MODELS_DIR"] == "/srv/loopvib/models"
        assert env["WHISPER_MODEL"] == "/srv/loopvib/models/whisper-small/ggml-small.bin" and env["WHISPER_THREADS"] == "2" and env["STUDIO_FFMPEG"] == "/usr/bin/ffmpeg"
    for s in (api, worker): assert "/srv/loopvib/models:/srv/loopvib/models:ro" in s["volumes"], "the host folder, read-only"
    assert re.fullmatch(r"ollama/ollama:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}", ollama["image"]) and ollama["profiles"] == ["models"]
    assert "ollama-data:/root/.ollama" in ollama["volumes"] and "ollama-data" in c["volumes"] and ollama["restart"] == "unless-stopped"
    assert "ollama" not in str(api.get("depends_on", {})), "the API never waits for the model server"


def test_the_api_answers_health_with_no_model_file_and_no_model_server(client, monkeypatch):
    monkeypatch.setenv("WHISPER_MODEL", "/srv/loopvib/models/whisper-small/ggml-small.bin"); monkeypatch.setenv("OLLAMA_URL", "http://ollama:11434"); monkeypatch.setenv("MODELS_DIR", "/srv/loopvib/models")
    from app import captions
    assert captions.whisper_model() is None and captions.capable() is False      # says so instead of failing
    assert client.get("/health").status_code == 200 and client.get("/health/live").status_code == 200

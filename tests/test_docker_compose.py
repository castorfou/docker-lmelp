"""
Tests for docker-compose.yml configuration.

This test suite verifies that services are correctly configured,
particularly focusing on healthcheck endpoints.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml


class TestDockerComposeConfiguration:
    """Tests for docker-compose.yml service configurations."""

    def test_docker_compose_file_exists(self):
        """Verify that docker-compose.yml exists."""
        import os

        assert os.path.exists("docker-compose.yml"), "docker-compose.yml should exist"

    def test_backend_service_exists(self):
        """Verify that backend service is defined in docker-compose.yml."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)

        assert "services" in config, "docker-compose.yml should have services"
        assert "backend" in config["services"], "backend service should be defined"

    def test_backend_healthcheck_exists(self):
        """Verify that backend service has a healthcheck configured."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)

        backend = config["services"]["backend"]
        assert "healthcheck" in backend, "backend service should have healthcheck"
        assert "test" in backend["healthcheck"], "healthcheck should have test command"

    def test_backend_healthcheck_uses_health_endpoint(self):
        """Verify that backend healthcheck uses /health endpoint instead of /."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)

        backend = config["services"]["backend"]
        healthcheck_test = backend["healthcheck"]["test"]

        # The healthcheck test should be a list containing CMD, curl, -f, and the URL
        assert isinstance(healthcheck_test, list), "healthcheck test should be a list"
        assert len(healthcheck_test) >= 3, (
            "healthcheck test should have at least 3 items"
        )

        # Join the command to check the full URL
        command_str = " ".join(healthcheck_test)
        assert "/health" in command_str, (
            "backend healthcheck should use /health endpoint"
        )
        assert "http://localhost:8000/health" in command_str, (
            "backend healthcheck should use http://localhost:8000/health"
        )

    def test_backend_healthcheck_timing_parameters(self):
        """Verify that backend healthcheck has appropriate timing parameters."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)

        backend = config["services"]["backend"]
        healthcheck = backend["healthcheck"]

        # Check that timing parameters are present
        assert "interval" in healthcheck, "healthcheck should have interval"
        assert "timeout" in healthcheck, "healthcheck should have timeout"
        assert "retries" in healthcheck, "healthcheck should have retries"
        assert "start_period" in healthcheck, "healthcheck should have start_period"

        # Check values are reasonable (as strings with time units)
        assert healthcheck["interval"] == "30s", "interval should be 30s"
        assert healthcheck["timeout"] == "10s", "timeout should be 10s"
        assert healthcheck["retries"] == 3, "retries should be 3"
        assert healthcheck["start_period"] == "30s", "start_period should be 30s"

    def test_frontend_healthcheck_uses_health_endpoint(self):
        """Verify that frontend also uses /health endpoint (best practice check)."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)

        # Check if frontend service exists
        if "frontend" not in config["services"]:
            return  # Skip if frontend doesn't exist

        frontend = config["services"]["frontend"]
        if "healthcheck" not in frontend:
            return  # Skip if no healthcheck

        healthcheck_test = frontend["healthcheck"]["test"]
        command_str = " ".join(healthcheck_test)

        # Frontend should use /health endpoint (not check for root)
        assert "/health" in command_str, (
            "frontend healthcheck should use /health endpoint"
        )


class TestBabelioCacheConfiguration:
    """Tests for Babelio cache externalization in backend service."""

    def _get_backend(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["backend"]

    def _get_env_list(self, backend):
        """Return backend environment as a list of strings."""
        env = backend.get("environment", [])
        if isinstance(env, dict):
            return [f"{k}={v}" for k, v in env.items()]
        return env

    def test_backend_has_babelio_cache_dir_env(self):
        """Verify that backend defines BABELIO_CACHE_DIR environment variable."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "BABELIO_CACHE_DIR" in env_keys, (
            "backend should define BABELIO_CACHE_DIR environment variable"
        )

    def test_backend_has_babelio_fair_sec_env(self):
        """Verify that backend defines BABELIO_FAIR_SEC environment variable."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "BABELIO_FAIR_SEC" in env_keys, (
            "backend should define BABELIO_FAIR_SEC environment variable"
        )

    def test_backend_has_babelio_cache_day_env(self):
        """Verify that backend defines BABELIO_CACHE_DAY environment variable."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "BABELIO_CACHE_DAY" in env_keys, (
            "backend should define BABELIO_CACHE_DAY environment variable"
        )

    def test_babelio_cache_dir_fixed_value(self):
        """Verify that BABELIO_CACHE_DIR is set to /cache/babelio (fixed path)."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        cache_dir_entry = next(
            (e for e in env_list if e.startswith("BABELIO_CACHE_DIR=")), None
        )
        assert cache_dir_entry is not None, "BABELIO_CACHE_DIR should be defined"
        assert cache_dir_entry == "BABELIO_CACHE_DIR=/cache/babelio", (
            "BABELIO_CACHE_DIR should be set to /cache/babelio"
        )

    def test_backend_has_babelio_cache_volume(self):
        """Verify that backend mounts an external volume for Babelio cache."""
        backend = self._get_backend()
        volumes = backend.get("volumes", [])
        has_babelio_volume = any("/cache/babelio" in str(v) for v in volumes)
        assert has_babelio_volume, "backend should mount a volume for /cache/babelio"

    def test_babelio_cache_volume_uses_env_variable(self):
        """Verify that Babelio cache volume path is configurable via BABELIO_CACHE_PATH."""
        backend = self._get_backend()
        volumes = backend.get("volumes", [])
        babelio_volume = next((v for v in volumes if "/cache/babelio" in str(v)), None)
        assert babelio_volume is not None, "Babelio cache volume should exist"
        assert "BABELIO_CACHE_PATH" in str(babelio_volume), (
            "Babelio cache volume should use BABELIO_CACHE_PATH variable"
        )


class TestLmelpExportGhTokenConfiguration:
    """Tests for GH_TOKEN provisioning on the lmelp-export service (issue #56)."""

    def _get_lmelp_export(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["lmelp-export"]

    def _get_env_list(self, service):
        """Return service environment as a list of strings."""
        env = service.get("environment", [])
        if isinstance(env, dict):
            return [f"{k}={v}" for k, v in env.items()]
        return env

    def test_lmelp_export_has_gh_token_env(self):
        """Verify that lmelp-export defines a GH_TOKEN environment variable."""
        service = self._get_lmelp_export()
        env_list = self._get_env_list(service)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "GH_TOKEN" in env_keys, (
            "lmelp-export should define GH_TOKEN environment variable "
            "(required by 'export-and-publish-release' for 'gh release upload')"
        )

    def test_gh_token_uses_env_variable(self):
        """Verify that GH_TOKEN is passed through from the host .env, not hardcoded."""
        service = self._get_lmelp_export()
        env_list = self._get_env_list(service)
        gh_token_entry = next((e for e in env_list if e.startswith("GH_TOKEN=")), None)
        assert gh_token_entry is not None, "GH_TOKEN should be defined"
        assert "${GH_TOKEN" in gh_token_entry, (
            "GH_TOKEN should be passed through via the GH_TOKEN env variable, "
            "not hardcoded"
        )


class TestLmelpExportLogVolumeConfiguration:
    """Tests for lmelp-export log persistence (issue #56).

    The publish-loop embedded in the ghcr.io/castorfou/lmelp-mobile-export
    image (lmelp-mobile#153) writes to /var/log/publish-data-release.log
    *inside* the container. Without a bind-mounted volume on /var/log, that log is lost
    whenever the container is recreated and never visible on the host.
    """

    def _get_lmelp_export(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["lmelp-export"]

    def test_lmelp_export_has_log_volume(self):
        """Verify that lmelp-export mounts a host volume on /var/log."""
        service = self._get_lmelp_export()
        volumes = service.get("volumes", [])
        has_log_volume = any(":/var/log" in str(v) for v in volumes)
        assert has_log_volume, (
            "lmelp-export should mount a volume on /var/log so the publish "
            "loop log (publish-data-release.log) survives container recreation"
        )

    def test_log_volume_uses_env_variable(self):
        """Verify that the log volume path is configurable via an env variable."""
        service = self._get_lmelp_export()
        volumes = service.get("volumes", [])
        log_volume = next((v for v in volumes if ":/var/log" in str(v)), None)
        assert log_volume is not None, "Log volume should exist"
        assert "LMELP_EXPORT_LOG_PATH" in str(log_volume), (
            "Log volume should be configurable via LMELP_EXPORT_LOG_PATH"
        )

    def test_log_volume_default_path(self):
        """Verify the default host path of the lmelp-export log volume.

        Kept at ./data/logs/lmelp-export so existing deployments need no
        migration. Nesting is harmless: lmelp-export runs as root, and no
        other service chowns ./data/logs (issue #51 rule).
        """
        service = self._get_lmelp_export()
        volumes = service.get("volumes", [])
        log_volume = next((v for v in volumes if ":/var/log" in str(v)), None)
        assert log_volume is not None, "Log volume should exist"
        assert "./data/logs/lmelp-export" in str(log_volume), (
            "lmelp-export log path should default to ./data/logs/lmelp-export"
        )


class TestLmelpExportPublishLoopConfiguration:
    """Tests for the hourly publish loop and its ntfy notifications (issue #77).

    Since lmelp-mobile#153, the lmelp-mobile-export image runs
    'export-and-publish-release' every PUBLISH_INTERVAL seconds and notifies
    ntfy on each real publication, on the first failure and on recovery. The
    ok/failed state lives in /var/lib/lmelp-export/last_status: without a
    volume, a container recreated during an outage restarts from "ok" and the
    recovery notification is never sent.
    """

    def _get_services(self):
        with open("docker-compose.yml") as f:
            return yaml.safe_load(f)["services"]

    def _env_entry(self, service, key):
        return next(
            (e for e in service.get("environment", []) if e.startswith(f"{key}=")),
            None,
        )

    @pytest.mark.parametrize("key", ["NTFY_SERVER_URL", "NTFY_TOPIC"])
    def test_ntfy_env_shared_with_backend(self, key):
        """lmelp-export reads the same .env variables as backend (shared topic)."""
        services = self._get_services()
        export_entry = self._env_entry(services["lmelp-export"], key)
        assert export_entry is not None, f"lmelp-export should define {key}"
        assert export_entry == self._env_entry(services["backend"], key), (
            f"lmelp-export {key} should be passed through exactly like backend's "
            f"(same .env variable, shared ntfy topic)"
        )

    def test_publish_interval_defaults_to_one_hour(self):
        entry = self._env_entry(
            self._get_services()["lmelp-export"], "PUBLISH_INTERVAL"
        )
        assert entry == "PUBLISH_INTERVAL=${PUBLISH_INTERVAL:-3600}", (
            "PUBLISH_INTERVAL should be overridable from .env, default 3600 s"
        )

    def _state_volume(self):
        volumes = self._get_services()["lmelp-export"].get("volumes", [])
        return next(
            (v for v in volumes if str(v).endswith(":/var/lib/lmelp-export")), None
        )

    def test_state_volume_mounted(self):
        assert self._state_volume() is not None, (
            "lmelp-export should persist /var/lib/lmelp-export (last_status) so "
            "the ntfy failure/recovery state survives container recreation"
        )

    def test_state_volume_uses_env_variable_and_default(self):
        volume = str(self._state_volume())
        assert volume.startswith(
            "${LMELP_EXPORT_STATE_PATH:-./data/logs/lmelp-export-state}"
        ), (
            "State volume should use LMELP_EXPORT_STATE_PATH, default "
            "./data/logs/lmelp-export-state"
        )

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    @pytest.mark.parametrize("var", ["PUBLISH_INTERVAL", "LMELP_EXPORT_STATE_PATH"])
    def test_env_examples_document_new_variables(self, env_file, var):
        with open(env_file) as f:
            assert var in f.read(), f"{env_file} should document {var}"

    def test_nas_env_example_uses_absolute_state_path(self):
        """Portainer resolves relative paths from its own directory (CLAUDE.md)."""
        with open(".env.nas.example") as f:
            line = next(
                (raw for raw in f if raw.startswith("LMELP_EXPORT_STATE_PATH=")),
                None,
            )
        assert line is not None, ".env.nas.example should set LMELP_EXPORT_STATE_PATH"
        assert line.split("=", 1)[1].startswith("/volume1/"), (
            "LMELP_EXPORT_STATE_PATH must be absolute in .env.nas.example"
        )


class TestStreamlitServiceRemoved:
    """Tests for the removal of the historical Streamlit app (issue #71).

    back-office-lmelp replaced the Streamlit lmelp app (back-office-lmelp#302)
    and was renamed "lmelp" (back-office-lmelp#315). The stack no longer runs
    the lmelp service / lmelp-frontoffice container (port 8501), and the public
    URL lmelp.ascot63.synology.me now targets the back-office frontend.
    """

    REMOVED_ENV_VARS = (
        "LMELP_PORT",
        "LMELP_MODE",
        "DB_LOGS",
        "RSS_LMELP_URL",
        "LOG_PATH",
    )

    @staticmethod
    def _load_compose() -> dict[str, Any]:
        with open("docker-compose.yml") as f:
            config: dict[str, Any] = yaml.safe_load(f)
        return config

    def test_lmelp_service_removed(self):
        """The Streamlit lmelp service is no longer defined."""
        assert "lmelp" not in self._load_compose()["services"], (
            "the Streamlit lmelp service should be removed from docker-compose.yml"
        )

    def test_no_lmelp_frontoffice_container(self):
        """No service still runs the lmelp-frontoffice container."""
        services = self._load_compose()["services"]
        names = [s.get("container_name") for s in services.values()]
        assert "lmelp-frontoffice" not in names

    def test_streamlit_port_not_published(self):
        """No service publishes the Streamlit port 8501."""
        services = self._load_compose()["services"]
        ports = [str(p) for s in services.values() for p in s.get("ports", [])]
        assert not any("8501" in p for p in ports), (
            f"port 8501 (Streamlit) should no longer be published, got {ports}"
        )

    def test_compose_no_longer_references_streamlit_variables(self):
        """docker-compose.yml no longer reads the Streamlit-only variables."""
        import re

        with open("docker-compose.yml") as f:
            content = f.read()
        referenced = set(re.findall(r"\$\{([A-Z_]+)", content))
        leftovers = referenced.intersection(self.REMOVED_ENV_VARS)
        assert not leftovers, (
            f"docker-compose.yml still references Streamlit variables: {leftovers}"
        )

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_drop_streamlit_variables(self, env_file):
        """The .env templates no longer define the Streamlit-only variables."""
        import re

        with open(env_file) as f:
            defined = set(re.findall(r"^([A-Z_]+)=", f.read(), re.MULTILINE))
        leftovers = defined.intersection(self.REMOVED_ENV_VARS)
        assert not leftovers, f"{env_file} still defines {sorted(leftovers)}"

    def test_docs_no_longer_mention_lmelp_bo(self):
        """Acceptance criterion: no more lmelp-bo in README.md or docs/
        (docs/claude/memory/ keeps the project history and is excluded)."""
        from pathlib import Path

        files = [Path("README.md")] + [
            p for p in Path("docs").rglob("*.md") if "claude/memory" not in p.as_posix()
        ]
        offenders = [str(p) for p in files if "lmelp-bo" in p.read_text()]
        assert not offenders, f"lmelp-bo is still mentioned in {offenders}"

    def test_reverse_proxy_lmelp_targets_backoffice_frontend(self):
        """The DSM reverse proxy rule 'lmelp' now targets the back-office
        frontend (port 8081 on the NAS), not Streamlit (8501)."""
        with open("docs/user/migration-nas.md") as f:
            content = f.read()
        marker = "- Reverse Proxy Name: lmelp\n"
        assert marker in content, "reverse proxy rule 'lmelp' should be documented"
        rule = content.split(marker, 1)[1].split("\n## ", 1)[0]
        assert "Port: 8081" in rule, "the 'lmelp' rule should target port 8081"
        assert "8501" not in rule, "the 'lmelp' rule should no longer target 8501"


class TestBackendAudioSyncConfiguration:
    """Tests for the backend audio volume + RSS sync env vars (issue #64).

    back-office-lmelp#295 adds `POST /api/rss/sync`, which downloads audio
    files for new "livres" episodes. The backend service needs the AUDIO_PATH
    volume plus the env vars read by back-office-lmelp's settings module.
    """

    def _get_backend(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["backend"]

    def _get_env_list(self, backend):
        """Return backend environment as a list of strings."""
        env = backend.get("environment", [])
        if isinstance(env, dict):
            return [f"{k}={v}" for k, v in env.items()]
        return env

    def test_backend_has_audio_volume(self):
        """Verify that backend mounts a volume for /app/audios."""
        backend = self._get_backend()
        volumes = backend.get("volumes", [])
        has_audio_volume = any(":/app/audios" in str(v) for v in volumes)
        assert has_audio_volume, "backend should mount a volume for /app/audios"

    def test_audio_volume_uses_env_variable(self):
        """Verify that the audio volume path is configurable via AUDIO_PATH."""
        backend = self._get_backend()
        volumes = backend.get("volumes", [])
        audio_volume = next((v for v in volumes if ":/app/audios" in str(v)), None)
        assert audio_volume is not None, "Audio volume should exist"
        assert "AUDIO_PATH" in str(audio_volume), (
            "Audio volume should be configurable via AUDIO_PATH"
        )

    def test_backend_has_audio_storage_path_env(self):
        """Verify AUDIO_STORAGE_PATH is fixed to the mounted audio path."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        entry = next((e for e in env_list if e.startswith("AUDIO_STORAGE_PATH=")), None)
        assert entry is not None, "AUDIO_STORAGE_PATH should be defined"
        assert entry == "AUDIO_STORAGE_PATH=/app/audios", (
            "AUDIO_STORAGE_PATH should be fixed to /app/audios"
        )

    def test_backend_has_rss_masque_et_la_plume_url_env(self):
        """Verify that backend defines RSS_MASQUE_ET_LA_PLUME_URL with a default."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        entry = next(
            (e for e in env_list if e.startswith("RSS_MASQUE_ET_LA_PLUME_URL=")), None
        )
        assert entry is not None, "RSS_MASQUE_ET_LA_PLUME_URL should be defined"
        assert "https://radiofrance-podcast.net/podcast09/rss_14007.xml" in entry, (
            "RSS_MASQUE_ET_LA_PLUME_URL should default to the France Inter RSS feed"
        )

    def test_backend_has_rss_duree_mini_minutes_env(self):
        """Verify that backend defines RSS_DUREE_MINI_MINUTES with default 15."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        entry = next(
            (e for e in env_list if e.startswith("RSS_DUREE_MINI_MINUTES=")), None
        )
        assert entry is not None, "RSS_DUREE_MINI_MINUTES should be defined"
        assert "15" in entry, "RSS_DUREE_MINI_MINUTES should default to 15"

    def test_backend_has_ntfy_server_url_env(self):
        """Verify that backend defines NTFY_SERVER_URL environment variable."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "NTFY_SERVER_URL" in env_keys, (
            "backend should define NTFY_SERVER_URL environment variable"
        )

    def test_backend_has_ntfy_topic_env(self):
        """Verify that backend defines NTFY_TOPIC environment variable."""
        backend = self._get_backend()
        env_list = self._get_env_list(backend)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "NTFY_TOPIC" in env_keys, (
            "backend should define NTFY_TOPIC environment variable"
        )


class TestBackendPgxConfiguration:
    """Tests for PGX transcription environment variables on backend (issue #66).

    back-office-lmelp#302 ported the PGX transcription pipeline from lmelp to
    the backend service (page /transcription-pgx, endpoints /api/pgx/*). The
    backend gets its own dedicated SSH key (pgx_ed25519), distinct from the
    historical key of the removed Streamlit lmelp service (pgx_lmelp_ed25519,
    issues #58 and #71).
    """

    def _get_backend(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["backend"]

    def _get_env_list(self, service):
        """Return service environment as a list of strings."""
        env = service.get("environment", [])
        if isinstance(env, dict):
            return [f"{k}={v}" for k, v in env.items()]
        return env

    def test_backend_has_pgx_host_env(self):
        """Verify that backend defines a PGX_HOST environment variable."""
        service = self._get_backend()
        env_list = self._get_env_list(service)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "PGX_HOST" in env_keys, (
            "backend should define PGX_HOST environment variable"
        )

    def test_backend_has_pgx_user_env(self):
        """Verify that backend defines a PGX_USER environment variable."""
        service = self._get_backend()
        env_list = self._get_env_list(service)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "PGX_USER" in env_keys, (
            "backend should define PGX_USER environment variable"
        )

    def test_backend_has_pgx_ssh_key_path_env(self):
        """Verify PGX_SSH_KEY_PATH is fixed to the backend's dedicated key.

        Must differ from lmelp's pgx_lmelp_ed25519 (back-office-lmelp#302
        deliberately generates its own key rather than reusing lmelp's).
        """
        service = self._get_backend()
        env_list = self._get_env_list(service)
        key_path_entry = next(
            (e for e in env_list if e.startswith("PGX_SSH_KEY_PATH=")), None
        )
        assert key_path_entry is not None, "PGX_SSH_KEY_PATH should be defined"
        assert (
            key_path_entry
            == "PGX_SSH_KEY_PATH=/app/keys/pgx_ed25519"  # pragma: allowlist secret
        ), "PGX_SSH_KEY_PATH should be fixed to /app/keys/pgx_ed25519"

    def test_backend_has_pgx_remote_audio_root_env(self):
        """Verify that backend defines a PGX_REMOTE_AUDIO_ROOT environment variable."""
        service = self._get_backend()
        env_list = self._get_env_list(service)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "PGX_REMOTE_AUDIO_ROOT" in env_keys, (
            "backend should define PGX_REMOTE_AUDIO_ROOT environment variable"
        )

    def test_backend_has_pgx_remote_transcription_root_env(self):
        """Verify that backend defines a PGX_REMOTE_TRANSCRIPTION_ROOT env variable."""
        service = self._get_backend()
        env_list = self._get_env_list(service)
        env_keys = [e.split("=")[0] for e in env_list]
        assert "PGX_REMOTE_TRANSCRIPTION_ROOT" in env_keys, (
            "backend should define PGX_REMOTE_TRANSCRIPTION_ROOT environment variable"
        )

    @pytest.mark.parametrize("var", ["PGX_HOST_KEY", "PGX_HOST_CANDIDATES"])
    def test_backend_forwards_pgx_host_discovery_env(self, var):
        """Backend receives PGX host key and candidate ranges from .env (issue #87).

        back-office-lmelp identifies PGX by its SSH host key (ADR 0002) and
        searches PGX_HOST_CANDIDATES when PGX_HOST no longer answers. Without
        the passthrough, the .env value never reaches the container.
        """
        env_list = self._get_env_list(self._get_backend())
        assert f"{var}=${{{var}:-}}" in env_list, (
            f"backend should forward {var} from .env with an empty default"
        )

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    @pytest.mark.parametrize("var", ["PGX_HOST_KEY", "PGX_HOST_CANDIDATES"])
    def test_env_examples_document_pgx_host_discovery(self, env_file, var):
        """Both env templates expose the PGX host discovery variables."""
        with open(env_file) as f:
            assert var in f.read(), f"{env_file} should document {var}"

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_explain_how_to_read_pgx_host_key(self, env_file):
        """Both env templates say where to read PGX's host key (on PGX itself)."""
        with open(env_file) as f:
            assert "cat /etc/ssh/ssh_host_ed25519_key.pub" in f.read(), (
                f"{env_file} should say how to read PGX's host key on PGX"
            )

    def test_backend_has_pgx_keys_volume(self):
        """Verify that backend mounts a persistent volume on /app/keys."""
        service = self._get_backend()
        volumes = service.get("volumes", [])
        has_pgx_keys_volume = any(":/app/keys" in str(v) for v in volumes)
        assert has_pgx_keys_volume, (
            "backend should mount a volume for /app/keys so the dedicated PGX "
            "SSH key survives container recreation"
        )

    def test_pgx_backend_keys_volume_uses_env_variable(self):
        """Verify the PGX keys volume path is configurable via PGX_BACKEND_KEYS_PATH."""
        service = self._get_backend()
        volumes = service.get("volumes", [])
        pgx_keys_volume = next((v for v in volumes if ":/app/keys" in str(v)), None)
        assert pgx_keys_volume is not None, "PGX keys volume should exist"
        assert "PGX_BACKEND_KEYS_PATH" in str(pgx_keys_volume), (
            "backend PGX keys volume should be configurable via PGX_BACKEND_KEYS_PATH"
        )


class TestPgxKeysWatchdogConfiguration:
    """Tests for the PGX SSH key permissions watchdog (issue #61).

    The lmelp image generates the dedicated PGX SSH private key with correct
    permissions (600, via ssh-keygen) at first startup, but something external
    to both lmelp and docker-lmelp (most likely the NAS's own ACL
    synchronization) has been observed resetting it to 755 afterwards. Since
    docker-lmelp does not build the lmelp image (pulled from ghcr.io), it
    cannot inject a fix into its entrypoint -- instead a lightweight sidecar
    service periodically re-applies safe permissions, mirroring the
    self-healing ownership watchdog already used for MongoDB (issue #51).
    """

    def _get_watchdog(self):
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        return config["services"]["pgx-keys-watchdog"]

    def test_pgx_keys_watchdog_service_exists(self):
        """Verify that the pgx-keys-watchdog service is defined."""
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        assert "pgx-keys-watchdog" in config["services"], (
            "pgx-keys-watchdog service should be defined"
        )

    def test_pgx_keys_watchdog_mounts_pgx_keys_volume(self):
        """Verify that the watchdog mounts the same PGX_KEYS_PATH volume."""
        service = self._get_watchdog()
        volumes = service.get("volumes", [])
        assert volumes, "pgx-keys-watchdog should mount a volume"
        assert any("PGX_KEYS_PATH" in str(v) for v in volumes), (
            "pgx-keys-watchdog should mount the volume configured via PGX_KEYS_PATH"
        )

    def test_pgx_keys_watchdog_command_chmods_private_key_to_600(self):
        """Verify that the watchdog command restores 600 on the private key."""
        service = self._get_watchdog()
        command = service.get("command", "")
        assert "chmod 600" in command, (
            "pgx-keys-watchdog command should chmod the private key to 600"
        )
        assert "pgx_lmelp_ed25519" in command, (
            "pgx-keys-watchdog command should target the PGX private key file"
        )

    def test_pgx_keys_watchdog_mounts_backend_pgx_keys_volume(self):
        """Verify the watchdog also mounts the backend's PGX_BACKEND_KEYS_PATH
        volume (issue #66) -- extended rather than duplicated into a second
        service, per CLAUDE.md guidance on watchdog sidecars."""
        service = self._get_watchdog()
        volumes = service.get("volumes", [])
        assert any("PGX_BACKEND_KEYS_PATH" in str(v) for v in volumes), (
            "pgx-keys-watchdog should also mount the volume configured via "
            "PGX_BACKEND_KEYS_PATH"
        )

    def test_pgx_keys_watchdog_command_chmods_backend_private_key_to_600(self):
        """Verify that the watchdog command also restores 600 on the
        backend's dedicated private key (pgx_ed25519, issue #66)."""
        service = self._get_watchdog()
        command = service.get("command", "")
        assert "pgx_ed25519" in command, (
            "pgx-keys-watchdog command should target the backend PGX private "
            "key file (pgx_ed25519)"
        )
        # pgx_ed25519 must appear as its own token, not just as a substring
        # of pgx_lmelp_ed25519.
        assert "/pgx_ed25519" in command, (
            "pgx-keys-watchdog command should chmod the backend key path "
            "(distinct from pgx_lmelp_ed25519)"
        )

    def test_pgx_keys_watchdog_has_restart_policy(self):
        """Verify that the watchdog restarts automatically."""
        service = self._get_watchdog()
        assert service.get("restart") == "unless-stopped", (
            "pgx-keys-watchdog should have restart: unless-stopped"
        )


class TestMongoHealthcheckHome:
    """Issue #69: the official mongo image sets HOME=/data/db, i.e. the
    MONGO_DATA_PATH volume. Every mongosh call from the healthcheck (every
    10 s) wrote a session log under /data/db/.mongodb/mongosh/ and pruned
    older ones, so file-level backups of the data folder (Hyper Backup,
    rsync) saw files vanish mid-copy and ended in "partial success"."""

    @staticmethod
    def _mongo_healthcheck() -> dict:
        with open("docker-compose.yml") as f:
            config = yaml.safe_load(f)
        healthcheck: dict[str, Any] = config["services"]["mongo"]["healthcheck"]
        return healthcheck

    def test_mongo_healthcheck_uses_cmd_shell(self):
        """Overriding HOME inline requires a shell: CMD-SHELL, not CMD."""
        test = self._mongo_healthcheck()["test"]
        assert test[0] == "CMD-SHELL", (
            f"mongo healthcheck should use CMD-SHELL to set HOME, got {test[0]!r}"
        )

    def test_mongo_healthcheck_forces_home_outside_data_volume(self):
        """The healthcheck command must run mongosh with HOME=/tmp so its
        per-session files never land in the /data/db volume."""
        command = self._mongo_healthcheck()["test"][1]
        assert "HOME=/tmp mongosh" in command, (
            f"mongo healthcheck should run 'HOME=/tmp mongosh ...', got {command!r}"
        )
        assert "/data/db" not in command

    def test_mongo_healthcheck_still_pings(self):
        """The healthcheck must still ping the server and fail on error."""
        command = self._mongo_healthcheck()["test"][1]
        assert "ping" in command
        assert "|| exit 1" in command

    def test_mongo_healthcheck_timing_unchanged(self):
        """Timing parameters are unchanged by the HOME fix."""
        healthcheck = self._mongo_healthcheck()
        assert healthcheck["interval"] == "10s"
        assert healthcheck["timeout"] == "5s"
        assert healthcheck["retries"] == 5
        assert healthcheck["start_period"] == "20s"


class TestCalibreHostPathUsesDriveCopy:
    """CALIBRE_HOST_PATH mounts the Synology Drive copy, not the CWA library.

    The CWA library is refreshed only once a night by nightly-sync.sh, whereas the
    Drive copy (nightly-sync.sh's own source) is kept up to date within seconds.
    Both the back-office and lmelp-export read it (issue #79,
    castorfou/back-office-lmelp ADR 0001).
    """

    CWA_LIBRARY = "/volume1/docker/calibre-web-automated"

    @staticmethod
    def _env_value(path: str, key: str) -> str:
        with open(path) as f:
            for raw in f:
                if raw.startswith(f"{key}="):
                    return raw.split("=", 1)[1].strip()
        raise AssertionError(f"{path} should set {key}")

    @staticmethod
    def _nightly_sync_source_default() -> str:
        text = Path("scripts/nas/nightly-sync.sh").read_text()
        match = re.search(r'^SRC="\$\{CALIBRE_SOURCE_PATH:-(.+?)\}/"$', text, re.M)
        assert match, "nightly-sync.sh should define SRC from CALIBRE_SOURCE_PATH"
        return match.group(1)

    def test_nas_env_example_points_to_drive_copy(self):
        assert (
            self._env_value(".env.nas.example", "CALIBRE_HOST_PATH")
            == self._nightly_sync_source_default()
        ), (
            "CALIBRE_HOST_PATH should be the Synology Drive copy, i.e. the source "
            "that nightly-sync.sh copies into CWA"
        )

    def test_nas_env_example_does_not_mount_cwa_library(self):
        value = self._env_value(".env.nas.example", "CALIBRE_HOST_PATH")
        assert self.CWA_LIBRARY not in value
        assert value.startswith("/volume1/"), "Portainer needs an absolute path"

    @pytest.mark.parametrize(
        "path", sorted(str(p) for p in Path("docs/user").glob("*.md"))
    )
    def test_docs_no_longer_mount_cwa_library(self, path):
        assert f"CALIBRE_HOST_PATH={self.CWA_LIBRARY}" not in Path(path).read_text(), (
            f"{path} still documents CALIBRE_HOST_PATH on the CWA library"
        )

    @pytest.mark.parametrize(
        "path",
        [
            "docs/user/calibre-vers-app-mobile.md",
            "docs/user/migration-nas.md",
            "scripts/nas/nightly-sync.sh",
            "CLAUDE.md",
        ],
    )
    @pytest.mark.parametrize(
        "stale",
        [
            "lit donc la bibliothèque **CWA**",
            "lmelp-export lit cette bibliothèque CWA",
            "bibliothèque CWA lue via `CALIBRE_HOST_PATH`",
            "pointe vers la bibliothèque Calibre-Web-Automated",
        ],
    )
    def test_no_stale_cwa_reading_claim(self, path, stale):
        assert stale not in Path(path).read_text(), (
            f"{path} still says lmelp reads the CWA library ({stale!r})"
        )

    def test_delay_is_counted_from_drive_sync(self):
        text = Path("docs/user/calibre-vers-app-mobile.md").read_text()
        delay = text.split("## Délai entre Calibre et l'app", 1)[1].split("\n## ", 1)[0]
        assert "Synology Drive" in delay
        assert "nightly-sync.sh" not in delay


class TestPapService:
    """Service pap: the lmelp-pap web app (issue #94, lmelp-pap#58 and #64).

    The image serves the app on 8090 and keeps all its data under /data
    (cache/, processed/, audios/, logs/). Its entrypoint runs as root, remaps
    appuser to PUID/PGID and chowns /data recursively, as the backend does.
    """

    PAP_VOLUME = "${PAP_PATH_HOTE:-./data/pap}:/data"
    NAS_PAP_PATH = "/volume1/docker/lmelp/pap"

    @staticmethod
    def _services() -> dict[str, Any]:
        with open("docker-compose.yml") as f:
            config: dict[str, Any] = yaml.safe_load(f)
        services: dict[str, Any] = config["services"]
        return services

    def _pap(self) -> dict[str, Any]:
        services = self._services()
        assert "pap" in services, "pap service should be defined"
        pap: dict[str, Any] = services["pap"]
        return pap

    @staticmethod
    def _env_value(path: str, key: str) -> str:
        with open(path) as f:
            for raw in f:
                if raw.startswith(f"{key}="):
                    return raw.split("=", 1)[1].strip()
        raise AssertionError(f"{path} should set {key}")

    def test_pap_uses_lmelp_pap_image(self):
        pap = self._pap()
        assert pap["image"] == "ghcr.io/castorfou/lmelp-pap:latest"
        assert pap["container_name"] == "lmelp-pap"
        assert pap["restart"] == "unless-stopped"

    def test_pap_is_updated_by_watchtower(self):
        assert "com.centurylinklabs.watchtower.enable=true" in self._pap()["labels"]

    def test_pap_on_stack_network_and_depends_on_mongo(self):
        pap = self._pap()
        assert pap["networks"] == ["lmelp-network"]
        assert "mongo" in pap["depends_on"]

    AUDIOS_LMELP_VOLUME = "${AUDIO_PATH:-./data/audios}:/audios-lmelp"

    def test_pap_mounts_its_data_and_the_backoffice_audios(self):
        assert self._pap()["volumes"] == [self.PAP_VOLUME, self.AUDIOS_LMELP_VOLUME]

    def test_pap_audios_lmelp_is_the_backend_audio_folder(self):
        """pap copies a valid recording into the back-office audio folder
        (lmelp-pap#81, issue #99): same host source as backend's /app/audios."""
        backend_volumes = self._services()["backend"]["volumes"]
        source = self.AUDIOS_LMELP_VOLUME.rsplit(":", 1)[0]
        assert f"{source}:/app/audios" in backend_volumes

    def test_pap_receives_audios_lmelp_path(self):
        assert "PAP_AUDIOS_LMELP=/audios-lmelp" in self._pap()["environment"]

    @staticmethod
    def _nested(a: str, b: str) -> bool:
        a, b = a.rstrip("/"), b.rstrip("/")
        return a == b or a.startswith(b + "/") or b.startswith(a + "/")

    def test_pap_data_and_audio_path_defaults_not_nested(self):
        """pap chowns /data recursively: its host folder must not contain, or be
        inside, the back-office audio folder (issue #51 rule)."""
        assert not self._nested("./data/pap", "./data/audios")

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_pap_data_and_audio_path_not_nested(self, env_file):
        pap = self._env_value(env_file, "PAP_PATH_HOTE")
        audio = self._env_value(env_file, "AUDIO_PATH")
        assert not self._nested(pap, audio), f"{env_file}: {pap!r} vs {audio!r}"

    def test_configuration_doc_documents_audios_lmelp_mount(self):
        doc = Path("docs/user/configuration.md").read_text()
        section = doc.split("## Variables de l'appli pap", 1)[1].split("\n## ", 1)[0]
        assert "/audios-lmelp" in section
        assert "AUDIO_PATH" in section

    def test_pap_data_volume_mounted_only_in_pap(self):
        for name, service in self._services().items():
            if name == "pap":
                continue
            for volume in service.get("volumes", []):
                assert "PAP_PATH_HOTE" not in volume and "data/pap" not in volume, (
                    f"{name} must not mount the pap data volume ({volume!r})"
                )

    def test_pap_publishes_its_port(self):
        assert self._pap()["ports"] == ["${PAP_PORT:-8090}:8090"]

    def test_pap_receives_puid_pgid_like_backend(self):
        pap_env = self._pap()["environment"]
        backend_env = self._services()["backend"]["environment"]
        for entry in ("PUID=${PUID:-1000}", "PGID=${PGID:-1000}"):
            assert entry in pap_env
            assert entry in backend_env

    def test_pap_receives_mongo_uri_of_stack_mongo(self):
        """pap keeps its work in Mongo (pap_* collections, lmelp-pap ADR 0004):
        without MONGO_URI, POST /api/verifications answers 503 (issue #97)."""
        assert "MONGO_URI=mongodb://mongo:27017" in self._pap()["environment"]

    def test_pap_mongo_db_is_backend_database(self):
        pap_env = self._pap()["environment"]
        assert "MONGO_DB=${MONGO_DATABASE:-masque_et_la_plume}" in pap_env
        backend_env = self._services()["backend"]["environment"]
        assert (
            "MONGODB_URL=mongodb://mongo:27017/${MONGO_DATABASE:-masque_et_la_plume}"
            in backend_env
        )

    def test_pap_compose_block_no_longer_says_mongo_unused(self):
        content = Path("docker-compose.yml").read_text()
        block = content.split("\n  pap:\n", 1)[1].split("\nnetworks:", 1)[0]
        assert "pas encore utilisé" not in block

    def test_configuration_doc_documents_pap_mongo_variables(self):
        doc = Path("docs/user/configuration.md").read_text()
        section = doc.split("## Variables de l'appli pap", 1)[1].split("\n## ", 1)[0]
        assert "MONGO_URI" in section
        assert "MONGO_DB" in section
        assert "pap_" in section

    RADIOFRANCE_ENTRY = "RADIOFRANCE_API_TOKEN=${RADIOFRANCE_API_TOKEN:-}"

    def test_pap_receives_radiofrance_api_token(self):
        """pap reads the Radio France API (X-Token header) for the people of a
        broadcast and the description of a recording (issue #100)."""
        assert self.RADIOFRANCE_ENTRY in self._pap()["environment"]

    def test_radiofrance_api_token_passed_to_pap_only(self):
        for name, service in self._services().items():
            if name == "pap":
                continue
            env = service.get("environment", [])
            assert not any("RADIOFRANCE_API_TOKEN" in entry for entry in env), (
                f"{name} must not receive RADIOFRANCE_API_TOKEN"
            )

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_declare_empty_radiofrance_api_token(self, env_file):
        """The key is a secret: the examples declare it empty, never a value."""
        assert self._env_value(env_file, "RADIOFRANCE_API_TOKEN") == ""
        assert "developers.radiofrance.fr" in Path(env_file).read_text()

    def test_configuration_doc_documents_radiofrance_api_token(self):
        doc = Path("docs/user/configuration.md").read_text()
        section = doc.split("## Variables de l'appli pap", 1)[1].split("\n## ", 1)[0]
        assert "RADIOFRANCE_API_TOKEN" in section
        assert "developers.radiofrance.fr" in section

    PAP_GH_TOKEN_ENTRY = "GH_TOKEN=${PAP_GH_TOKEN:-}"

    def test_pap_receives_its_own_github_token(self):
        """The Publish button pushes the list to castorfou/lmelp-pap (issue #103)
        with a token of its own, distinct from lmelp-export's GH_TOKEN."""
        env = self._pap()["environment"]
        assert self.PAP_GH_TOKEN_ENTRY in env
        assert "GH_TOKEN=${GH_TOKEN:-}" not in env

    def test_pap_github_token_passed_to_pap_only(self):
        for name, service in self._services().items():
            if name == "pap":
                continue
            env = service.get("environment", [])
            assert not any("PAP_GH_TOKEN" in entry for entry in env), (
                f"{name} must not receive PAP_GH_TOKEN"
            )

    def test_pap_receives_same_ntfy_settings_as_backend(self):
        backend_env = self._services()["backend"]["environment"]
        pap_env = self._pap()["environment"]
        for entry in (
            "NTFY_SERVER_URL=${NTFY_SERVER_URL:-}",
            "NTFY_TOPIC=${NTFY_TOPIC:-}",
        ):
            assert entry in backend_env
            assert entry in pap_env

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_declare_empty_pap_github_token(self, env_file):
        """The token is a secret: the examples declare it empty, never a value."""
        assert self._env_value(env_file, "PAP_GH_TOKEN") == ""

    def test_configuration_doc_documents_pap_github_token(self):
        doc = Path("docs/user/configuration.md").read_text()
        section = doc.split("## Variables de l'appli pap", 1)[1].split("\n## ", 1)[0]
        assert "PAP_GH_TOKEN" in section
        assert "castorfou/lmelp-pap" in section
        assert "NTFY_TOPIC" in section

    def test_pap_keeps_image_healthcheck(self):
        """The image declares HEALTHCHECK on GET /health: not overridden here."""
        assert "healthcheck" not in self._pap()

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    @pytest.mark.parametrize("var", ["PAP_PORT", "PAP_PATH_HOTE"])
    def test_env_examples_document_pap_variables(self, env_file, var):
        assert re.search(rf"^{var}=", Path(env_file).read_text(), re.M), (
            f"{env_file} should set {var}"
        )

    def test_env_example_defaults_match_compose(self):
        assert self._env_value(".env.example", "PAP_PATH_HOTE") == "./data/pap"
        assert self._env_value(".env.example", "PAP_PORT") == "8090"
        # 8090 is already taken on the NAS: 8085 is published there instead.
        assert self._env_value(".env.nas.example", "PAP_PORT") == "8085"

    def test_nas_env_example_uses_absolute_pap_path(self):
        assert self._env_value(".env.nas.example", "PAP_PATH_HOTE") == self.NAS_PAP_PATH

    def test_nas_pap_path_not_nested_with_other_volumes(self):
        """pap chowns /data recursively: its host path must not contain, or sit
        inside, another service's volume (issue #51 rule, CLAUDE.md)."""
        text = Path(".env.nas.example").read_text()
        paths = dict(re.findall(r"^([A-Z_]*PATH[A-Z_]*)=(/\S+)$", text, re.M))
        pap = paths.pop("PAP_PATH_HOTE").rstrip("/")
        for var, path in paths.items():
            path = path.rstrip("/")
            assert not path.startswith(pap + "/") and not pap.startswith(path + "/"), (
                f"PAP_PATH_HOTE ({pap!r}) nested with {var} ({path!r})"
            )

    def test_default_pap_path_not_nested_with_other_volumes(self):
        content = Path("docker-compose.yml").read_text()
        defaults = dict(re.findall(r"\$\{([A-Z_]*PATH[A-Z_]*):-(\./[^}]+)\}", content))
        pap = defaults.pop("PAP_PATH_HOTE").rstrip("/")
        for var, path in defaults.items():
            path = path.rstrip("/")
            assert not path.startswith(pap + "/") and not pap.startswith(path + "/"), (
                f"PAP_PATH_HOTE default ({pap!r}) nested with {var} ({path!r})"
            )

    def test_pap_data_dir_kept_in_git(self):
        assert Path("data/pap/.gitkeep").exists()


class TestPapNasDocumentation:
    """docs/user/migration-nas.md covers what pap needs on the NAS (issue #94)."""

    DOC = "docs/user/migration-nas.md"

    @staticmethod
    def _section(text: str, title: str) -> str:
        return text.split(f"## {title}", 1)[1].split("\n## ", 1)[0]

    def test_step1_creates_pap_tree_and_seeds_it(self):
        step = self._section(Path(self.DOC).read_text(), "Étape 1")
        assert "pap/{cache,processed,audios,logs}" in step
        assert "data/raw/cache/" in step
        assert "data/processed/" in step

    def test_step8_reverse_proxy_entry_for_pap(self):
        step = self._section(Path(self.DOC).read_text(), "Étape 8")
        pap = step.split("**pap**", 1)[1]
        assert "pap.lmelp.ascot63.synology.me" in pap
        nas_port = TestPapService._env_value(".env.nas.example", "PAP_PORT")
        assert f"Port: {nas_port}" in pap
        assert f"`{nas_port}` dans\n`.env.nas.example`" in pap
        assert "Enable HSTS" in pap

    def test_step9_validates_pap_health_and_ownership(self):
        step = self._section(Path(self.DOC).read_text(), "Étape 9")
        assert "`pap`" in step
        assert "1027:1027" in step

    def test_step9_checks_pap_maturity_is_active(self):
        """MONGO_URI set: /api/donnees reports maturite_active (issue #97)."""
        step = self._section(Path(self.DOC).read_text(), "Étape 9")
        nas_port = TestPapService._env_value(".env.nas.example", "PAP_PORT")
        assert f":{nas_port}/api/donnees" in step
        assert "maturite_active" in step


class TestStreamingService:
    """lmelp-streaming serves the broadcasts' audio to lmelp-mobile, behind the
    listening key (issue #105, back-office-lmelp ADR 0003)."""

    VOLUME = "${AUDIO_PATH:-./data/audios}:/srv/audios:ro"
    PORT = "127.0.0.1:${STREAMING_PORT:-8082}:80"
    # Host ports already taken on the NAS by other services (issue #105).
    NAS_TAKEN_PORTS = {"8000", "8081", "8085", "8090"}

    def _streaming(self) -> dict[str, Any]:
        services = TestPapService._services()
        assert "streaming" in services, "streaming service should be defined"
        streaming: dict[str, Any] = services["streaming"]
        return streaming

    def test_streaming_uses_lmelp_streaming_image(self):
        streaming = self._streaming()
        assert streaming["image"] == "ghcr.io/castorfou/lmelp-streaming:latest"
        assert streaming["container_name"] == "lmelp-streaming"
        assert streaming["restart"] == "unless-stopped"

    def test_streaming_is_updated_by_watchtower(self):
        labels = self._streaming()["labels"]
        assert "com.centurylinklabs.watchtower.enable=true" in labels

    def test_streaming_published_on_loopback_only(self):
        """Only the DSM reverse proxy reaches it: it sets X-Real-IP, used for
        the per-IP rate limit."""
        assert self._streaming()["ports"] == [self.PORT]

    def test_streaming_reads_backoffice_audios_read_only(self):
        streaming = self._streaming()
        assert streaming["volumes"] == [self.VOLUME]
        backend_volumes = TestPapService._services()["backend"]["volumes"]
        source = self.VOLUME.split(":/srv/audios", 1)[0]
        assert f"{source}:/app/audios" in backend_volumes

    def test_streaming_joins_backend_on_stack_network(self):
        """nginx reaches the backend by its service name, backend:8000."""
        streaming = self._streaming()
        assert streaming["networks"] == ["lmelp-network"]
        assert "backend" in streaming["depends_on"]

    def test_streaming_healthcheck_uses_health_endpoint(self):
        healthcheck = self._streaming()["healthcheck"]
        assert healthcheck["test"] == [
            "CMD",
            "curl",
            "-f",
            "http://localhost/health",
        ]

    def test_streaming_logs_are_rotated(self):
        logging = self._streaming()["logging"]
        assert logging["driver"] == "json-file"
        assert logging["options"] == {"max-size": "10m", "max-file": "3"}

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_env_examples_set_streaming_port(self, env_file):
        assert TestPapService._env_value(env_file, "STREAMING_PORT") == "8082"

    @pytest.mark.parametrize("env_file", [".env.example", ".env.nas.example"])
    def test_streaming_port_not_used_by_another_service(self, env_file):
        port = TestPapService._env_value(env_file, "STREAMING_PORT")
        others = {
            line.split("=", 1)[1].strip()
            for line in Path(env_file).read_text().splitlines()
            if re.match(r"^[A-Z_]+_PORT=", line) and not line.startswith("STREAMING")
        }
        assert port not in others

    def test_nas_streaming_port_is_free_on_the_nas(self):
        port = TestPapService._env_value(".env.nas.example", "STREAMING_PORT")
        assert port not in self.NAS_TAKEN_PORTS


class TestStreamingDocumentation:
    """Configuration and NAS docs cover lmelp-streaming (issue #105)."""

    def test_configuration_doc_has_streaming_section(self):
        doc = Path("docs/user/configuration.md").read_text()
        section = doc.split("## Variables de lmelp-streaming", 1)[1]
        section = section.split("\n## ", 1)[0]
        assert "STREAMING_PORT" in section
        assert "/srv/audios" in section
        assert "172.16.0.0/12" in section

    def test_step8_reverse_proxy_entry_for_streaming(self):
        text = Path(TestPapNasDocumentation.DOC).read_text()
        step = TestPapNasDocumentation._section(text, "Étape 8")
        rule = step.split("**lmelp-streaming**", 1)[1]
        assert "lmelp-streaming.ascot63.synology.me" in rule
        assert "Enable HSTS" in rule
        assert "Access control profile: Internet" in rule
        assert "X-Real-IP" in rule
        assert "$remote_addr" in rule
        nas_port = TestPapService._env_value(".env.nas.example", "STREAMING_PORT")
        assert f"Port: {nas_port}" in rule

    def test_step9_validates_streaming_from_internet(self):
        text = Path(TestPapNasDocumentation.DOC).read_text()
        step = TestPapNasDocumentation._section(text, "Étape 9")
        assert "lmelp-streaming.ascot63.synology.me/health" in step
        assert "X-Lmelp-Cle" in step
        assert "206" in step
        assert "403" in step
        assert "lmelp-streaming.ascot63.synology.me/api/cle-ecoute" in step
        assert "docker network inspect" in step

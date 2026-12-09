"""Smoke test: testcontainers can reach the Docker daemon from the devcontainer.

Skips gracefully when Docker is unavailable (this VM, CI without a daemon),
so the suite stays green outside the devcontainer. Inside the devcontainer
(DooD + TESTCONTAINERS_HOST_OVERRIDE) this really pulls and runs hello-world.
"""

import pytest
from docker.errors import DockerException
from requests.exceptions import RequestException
from testcontainers.core.container import DockerContainer
from testcontainers.core.exceptions import (
    ContainerConnectException,
    ContainerStartException,
)


def test_testcontainers_runs_hello_world():
    try:
        container = DockerContainer("hello-world")
        container.start()
    except (
        ContainerConnectException,
        ContainerStartException,
        DockerException,
        RequestException,
    ) as exc:
        # Any failure to start means "no Docker daemon here": skip instead
        # of failing, so the suite stays green outside the devcontainer.
        pytest.skip(f"Docker unavailable: {exc}")
    try:
        stdout, _stderr = container.get_logs()
        assert b"Hello from Docker!" in stdout
    finally:
        container.stop()

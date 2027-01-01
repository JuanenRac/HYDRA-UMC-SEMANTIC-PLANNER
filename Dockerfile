# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - Container Build: Dockerfile
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
# Real, minimal image for the goal-decomposition/recovery HTTP API
# (api.py's own SemanticPlannerServer, stdlib http.server; the only
# dependency is the SDK, pinned in pyproject.toml to its published tag and
# installed from the archive of that tag, so the image needs no git). Same
# --addr/--port CLI the real CM5 systemd unit
# (systemd/hydra-umc-semantic-planner.service) already runs, just bound
# to 0.0.0.0 instead of 127.0.0.1 here - a container's own network
# namespace already isolates it the way the systemd unit's loopback bind
# does on bare metal, and 127.0.0.1 inside a container would be
# unreachable from HYDRA-UMC-COGNITIVE-NODE's own container over the
# compose network. Non-root, matching that same unit's own
# User=hydra-umc-semantic-planner. Consumed by
# HYDRA-UMC-COGNITIVE-NODE's own docker-compose.yml as the
# "semantic-planner" service.

FROM python:3.15-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE.md ./
COPY src ./src
COPY configs/container.json ./configs/container.json
RUN pip install --no-cache-dir .

RUN useradd --system --create-home --home-dir /home/hydra hydra
USER hydra

EXPOSE 8109
ENTRYPOINT ["hydra-umc-semantic-planner"]
# The container starts without a key and refuses every release until one is configured. --allow-open-network: the port is
# reached over the isolated compose network, without an identity key; do not publish it to a wider network that way.
CMD ["serve", "--config", "/app/configs/container.json", "--addr", "0.0.0.0", "--port", "8109", "--allow-open-network"]

# Winter Cup simulator: Python 3.9 + the official F1TENTH gym (v0.2.1), headless.
# Build:  docker build -t winter-cup .
# Run:    docker run --rm -it -v "$PWD":/workspace winter-cup python race.py timetrial gap_follow --map berlin --laps 3
FROM python:3.9-slim-bookworm

# git, so you can commit and submit from inside a Codespace
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates openssh-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /opt/winter-cup/requirements.txt
COPY scripts/install.sh /opt/winter-cup/scripts/install.sh
RUN sh /opt/winter-cup/scripts/install.sh

# Compile the simulator's numba code once at build time so the first race starts fast.
RUN python -c "import f110_gym.envs"

WORKDIR /workspace
CMD ["bash"]

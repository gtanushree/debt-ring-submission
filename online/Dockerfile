# The door and all the networks live in this one container. Build it in the folder of the project:
#     docker build -f online/Dockerfile -t debt-ring .

FROM python:3.13-slim AS packages
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /debt-ring
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --compile-bytecode

FROM python:3.13-slim
# tini is the first program in the container. When we end a network, it clears away what is left of its programs.
RUN apt-get update && apt-get install --yes --no-install-recommends tini && rm -rf /var/lib/apt/lists/*
WORKDIR /debt-ring
COPY --from=packages /debt-ring/.venv .venv
COPY . .
ENV PATH="/debt-ring/.venv/bin:$PATH"
USER nobody
EXPOSE 8080
ENTRYPOINT ["tini", "--"]
CMD ["python", "online/door.py"]

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Shallow-fetch exactly the baseline commit: the agent never sees later history.
WORKDIR /app/click
RUN git init -q . \
 && git remote add origin https://github.com/pallets/click.git \
 && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git checkout -q FETCH_HEAD \
 && git config --system user.email agent@example.com \
 && git config --system user.name agent \
 && git config --system --add safe.directory /app/click

RUN pip install --no-cache-dir -e . pytest==9.2.0

# The agent works as an unprivileged user that owns the repository.
RUN useradd -m agent && chown -R agent:agent /app/click

COPY . /tests/

# Record which tests pass on the pristine baseline *in this exact environment*.
RUN python -m pytest tests -p no:cacheprovider -q -o junit_family=xunit1 \
      --junitxml=/tests/baseline.xml > /dev/null 2>&1 || true

# syntax=docker/dockerfile:1.7

ARG UBUNTU_VERSION=24.04

FROM ubuntu:${UBUNTU_VERSION} AS builder
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates git gcc g++ binutils clang llvm lld nasm make cmake ninja-build \
    pkg-config libx11-xcb-dev libxcb1-dev libxcb-render0-dev libxcb-shape0-dev \
    libxcb-xfixes0-dev libxkbcommon-dev libxkbcommon-x11-dev libwayland-dev \
    python3 python3-pip python3-venv nodejs npm openjdk-21-jdk-headless \
    rustc cargo perl pciutils usbutils dmidecode iproute2 procps \
    systemd systemd-sysv dos2unix \
    mariadb-server mariadb-client libmariadb-dev \
    postgresql postgresql-client libpq-dev \
    sqlite3 libsqlite3-dev \
    redis-server redis-tools \
    && rm -rf /var/lib/apt/lists/*

# Ubuntu 24.04 uses PEP 668. Keep Python application dependencies in an
# isolated virtual environment and prefer prebuilt wheels for architecture safety.
ENV VIRTUAL_ENV=/opt/chimera-venv
RUN python3 -m venv "$VIRTUAL_ENV" && \
    "$VIRTUAL_ENV/bin/python" -m pip install --upgrade --no-cache-dir \
      --retries 5 --timeout 120 pip setuptools wheel
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

RUN set -eux; \
    pip_install() { \
      echo "[Chimera] Installing Python group: $*"; \
      "$VIRTUAL_ENV/bin/python" -m pip install --no-cache-dir \
        --retries 5 --timeout 120 --prefer-binary "$@"; \
    }; \
    pip_install requests beautifulsoup4 lxml; \
    pip_install web3 eth-keys eth-typing cryptography pycryptodome; \
    pip_install flask fastapi uvicorn sqlalchemy alembic; \
    pip_install psycopg2-binary mysql-connector-python redis celery; \
    pip_install pytest pytest-cov sphinx pylint black flake8 mypy; \
    pip_install jupyter ipython notebook; \
    pip_install numpy scipy pandas matplotlib seaborn scikit-learn; \
    pip_install nltk spacy gensim pillow opencv-python selenium; \
    if ! "$VIRTUAL_ENV/bin/python" -m pip install --no-cache-dir --retries 5 --timeout 120 --prefer-binary xgboost; then \
      echo "[Chimera][WARN] xgboost wheel unavailable; continuing"; \
    fi; \
    if ! "$VIRTUAL_ENV/bin/python" -m pip install --no-cache-dir --retries 5 --timeout 120 --prefer-binary lightgbm; then \
      echo "[Chimera][WARN] lightgbm wheel unavailable; continuing"; \
    fi; \
    "$VIRTUAL_ENV/bin/python" -m pip check; \
    "$VIRTUAL_ENV/bin/python" -m pip cache purge || true

WORKDIR /src
COPY . /src

# Verify that the database provider binaries are present in the builder image.
RUN bash /src/tools/databases/verify_database_providers.sh

# Normalize scripts in a POSIX /bin/sh-compatible RUN layer.
RUN set -eux; \
    find /src -type f \( \
      -name '*.sh' -o -name '*.bash' -o -name '*.command' -o \
      -name '*.ps1' -o -name 'Dockerfile*' -o \
      -name '*.yml' -o -name '*.yaml' \
    \) -print0 | xargs -0 -r dos2unix; \
    grep -RIlZ --exclude-dir=.git '^#!' /src | xargs -0 -r dos2unix; \
    find /src -type f \( -name '*.sh' -o -name '*.bash' -o -name '*.command' \) -print0 | \
      xargs -0 -r sed -i 's/\r$//'; \
    CR="$(printf '\r')"; \
    if find /src -type f \( -name '*.sh' -o -name '*.bash' -o -name '*.command' \) -print0 | \
         xargs -0 -r grep -Il "$CR" | grep -q .; then \
      echo 'CRLF remains in a shell script after normalization' >&2; \
      find /src -type f \( -name '*.sh' -o -name '*.bash' -o -name '*.command' \) -print0 | \
        xargs -0 -r grep -Il "$CR" || true; \
      exit 1; \
    fi
RUN cmake -S /src -B /build -G Ninja \
      -DCHIMERA_ENABLE_EXPERIMENTAL=ON \
      -DCHIMERA_ENABLE_CVEL=ON \
      -DCHIMERA_BUILD_STARTUP_RUNTIME=ON \
      -DCHIMERA_ENABLE_X86_ASM=ON \
    && cmake --build /build --parallel

FROM ubuntu:${UBUNTU_VERSION} AS runtime
ENV DEBIAN_FRONTEND=noninteractive CHIMERA_GUI=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates python3 nodejs npm network-manager network-manager-gnome pciutils usbutils dmidecode iproute2 procps \
    systemd systemd-sysv dosbox xterm \
    samba smbclient cifs-utils winbind libnss-winbind libpam-winbind \
    krb5-user realmd adcli sssd sssd-ad sssd-ldap sssd-tools ldap-utils \
    libsasl2-modules-gssapi-mit avahi-daemon avahi-utils gvfs-backends \
    udisks2 util-linux xorriso udftools file eject \
    && if apt-cache show wsdd >/dev/null 2>&1; then apt-get install -y --no-install-recommends wsdd || echo "[WARN] wsdd client install failed; DNS-SD remains available"; fi; \
    if apt-cache show dosbox-x >/dev/null 2>&1; then apt-get install -y --no-install-recommends dosbox-x || echo "[WARN] dosbox-x install failed; using DOSBox fallback"; fi \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /src /app
COPY --from=builder /build/chimera_server /usr/local/bin/chimera_server
COPY --from=builder /build/chimera_kernel /usr/local/bin/chimera_kernel

# Network browsing, directory integration and optical-media utilities.
RUN set -eux; \
    install -D -m 0755 /app/tools/network/chimera-network-browser.sh /usr/local/sbin/chimera-network-browser.sh; \
    install -D -m 0755 /app/tools/network/chimera-netctl.sh /usr/local/sbin/chimera-netctl.sh; \
    install -D -m 0755 /app/tools/service-manager.sh /usr/local/sbin/chimera-services; \
    install -D -m 0755 /app/tools/hosted/chimera-host-services.py /usr/local/bin/chimera-host-services; \
    install -D -m 0755 /app/tools/network/chimera_router_cli.py /usr/local/sbin/chimera-router-cli; \
    install -D -m 0644 /app/network/vendor-cli-compatibility.json /usr/share/chimera/vendor-cli-compatibility.json; \
    install -D -m 0644 /app/services/linux/service-catalog.json /usr/share/chimera/service-catalog.json; \
    install -D -m 0755 /app/tools/storage/chimera-media-mount.sh /usr/local/sbin/chimera-media-mount.sh; \
    install -D -m 0755 /app/tools/storage/chimera-init-layout.sh /usr/local/sbin/chimera-init-layout.sh; \
    install -D -m 0644 /app/services/network/chimera-wsdd.service /usr/lib/systemd/system/chimera-wsdd.service; \
    install -D -m 0644 /app/services/network/chimera-network-discovery.target /usr/lib/systemd/system/chimera-network-discovery.target; \
    install -D -m 0644 /app/services/storage/chimera-fhs-layout.service /usr/lib/systemd/system/chimera-fhs-layout.service; \
    install -D -m 0644 /app/services/network/avahi-smb.service /etc/avahi/services/chimera-smb.service; \
    getent group chimera >/dev/null 2>&1 || groupadd --system chimera; \
    id chimera >/dev/null 2>&1 || useradd --system --gid chimera --home-dir /nonexistent --shell /usr/sbin/nologin chimera; \
    install -d -m 0750 -o root -g chimera /usr/lib/chimera/signaling; \
    install -m 0640 -o root -g chimera /app/tools/network/signaling-server.mjs /usr/lib/chimera/signaling/signaling-server.mjs; \
    install -m 0640 -o root -g chimera /app/tools/network/package.json /usr/lib/chimera/signaling/package.json; \
    npm install --prefix /usr/lib/chimera/signaling --omit=dev --no-audit --no-fund; \
    chown -R root:chimera /usr/lib/chimera/signaling; chmod -R g+rX,o-rwx /usr/lib/chimera/signaling; \
    install -D -m 0644 /app/services/network/chimera-signaling.service /usr/lib/systemd/system/chimera-signaling.service; \
    install -D -m 0644 /app/services/network/signaling.env.example /usr/share/doc/chimera/signaling.env.example; \
    install -D -m 0644 /app/services/network/smb.conf.example /usr/share/chimera/examples/smb.conf.example; \
    install -D -m 0644 /app/desktop/aurora/network-browser.desktop /usr/share/applications/chimera-network-browser.desktop; \
    install -D -m 0644 /app/desktop/aurora/network-manager.desktop /usr/share/applications/chimera-network-manager.desktop; \
    install -D -m 0644 /app/desktop/aurora/optical-media.desktop /usr/share/applications/chimera-optical-media.desktop; \
    getent group wsdd >/dev/null 2>&1 || groupadd --system wsdd; \
    id wsdd >/dev/null 2>&1 || useradd --system --gid wsdd --home-dir /nonexistent --shell /usr/sbin/nologin wsdd; \
    install -d -m 0755 /etc/systemd/system/multi-user.target.wants; \
    ln -sfn /usr/lib/systemd/system/chimera-fhs-layout.service /etc/systemd/system/multi-user.target.wants/chimera-fhs-layout.service

# Final runtime safety pass for scripts copied from the source tree.
RUN set -eux; \
    find /app -type f \( -name '*.sh' -o -name '*.bash' -o -name '*.command' \) -print0 | \
      xargs -0 -r sed -i 's/\r$//'; \
    sed -i '1s/\r$//' /app/docker/entrypoint.sh; \
    chmod +x /app/docker/entrypoint.sh /app/hardware/host_scanner.py /app/desktop/aurora/gui_server.py; \
    useradd -m -u 10001 appuser; \
    chown -R appuser:appuser /app; \
    chown root:root /usr/local/bin/chimera_server /usr/local/bin/chimera_kernel; \
    chmod 0755 /usr/local/bin/chimera_server /usr/local/bin/chimera_kernel; \
    /bin/bash -n /app/docker/entrypoint.sh

EXPOSE 8000 8080 8780
ENTRYPOINT ["/app/docker/entrypoint.sh"]

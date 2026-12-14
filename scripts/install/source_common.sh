# shellcheck shell=bash
#
# Floppy guided installer - shared source-installation steps.
#
# The per-OS files (linux_source.sh, macos_source.sh) supply
# source_install_packages, source_locate_binaries, and source_register_service.
# Everything below is genuinely identical between the two.

RUN_DIR="$FLOPPY_ROOT/run"
VENV_DIR="$REPO_DIR/.venv"
SRC_DIR="$REPO_DIR/src"
STATIC_ROOT="$SRC_DIR/staticfiles"
UV_BIN_DIR="$FLOPPY_ROOT/bin"
UV="$UV_BIN_DIR/uv"

# Pinned to the version pyproject.toml requires, so the installer cannot pull a
# uv that refuses to run in this repository.
UV_VERSION=${FLOPPY_UV_VERSION:-0.12.3}

# The web app (web/, SvelteKit) runs on Node, as in the container (v2 P5-B).
# An official Node build pinned here, kept inside the installation like uv, so
# the system's Node (often older than web/package.json's engines) is never
# used or changed. Same major version as the container's Alpine Node (3.24: Node 24).
NODE_VERSION=${FLOPPY_NODE_VERSION:-24.24.0}
NODE_DIR="$FLOPPY_ROOT/node"
NODE="$NODE_DIR/bin/node"
WEB_DIR="$REPO_DIR/web"

_source_ensure_uv() {
    if [ -x "$UV" ] && [ "$("$UV" --version 2>/dev/null | awk '{print $2}')" = "$UV_VERSION" ]; then
        return 0
    fi
    if have uv && [ "$(uv --version 2>/dev/null | awk '{print $2}')" = "$UV_VERSION" ]; then
        UV=$(command -v uv)
        return 0
    fi
    step "Installing uv $UV_VERSION"
    note "uv installs the Python version Floppy needs without touching the system Python."
    mkdir -p "$UV_BIN_DIR"
    curl -LsSf "https://astral.sh/uv/${UV_VERSION}/install.sh" \
        | env UV_INSTALL_DIR="$UV_BIN_DIR" UV_UNMANAGED_INSTALL="$UV_BIN_DIR" INSTALLER_NO_MODIFY_PATH=1 sh \
        || fail "Could not install uv. Check the network connection and try again."
    [ -x "$UV" ] || fail "uv was not installed at $UV."
}

_source_node_platform() {
    local os arch
    case $FLOPPY_OS in
        Linux) os=linux ;;
        Darwin) os=darwin ;;
        *) fail "No Node build for $FLOPPY_OS." ;;
    esac
    case $FLOPPY_ARCH in
        x86_64|amd64) arch=x64 ;;
        aarch64|arm64) arch=arm64 ;;
        *) fail "No Node build for the $FLOPPY_ARCH processor. Floppy's web app needs Node $NODE_VERSION." ;;
    esac
    printf '%s-%s' "$os" "$arch"
}

_source_sha256() {
    if have sha256sum; then
        sha256sum "$1" | awk '{print $1}'
    else
        shasum -a 256 "$1" | awk '{print $1}'
    fi
}

_source_ensure_node() {
    if [ -x "$NODE" ] && [ "$("$NODE" --version 2>/dev/null)" = "v$NODE_VERSION" ]; then
        return 0
    fi
    step "Installing Node $NODE_VERSION"
    note "Node runs Floppy's web app. It is kept inside the installation; the system's Node is not used or changed."
    local platform name base tmp expected actual
    platform=$(_source_node_platform)
    name="node-v$NODE_VERSION-$platform"
    base="https://nodejs.org/dist/v$NODE_VERSION"
    tmp=$(mktemp -d)
    curl -fLsS "$base/$name.tar.gz" -o "$tmp/$name.tar.gz" \
        && curl -fLsS "$base/SHASUMS256.txt" -o "$tmp/SHASUMS256.txt" \
        || { rm -rf "$tmp"; fail "Could not download Node $NODE_VERSION. Check the network connection and try again."; }
    # The published checksum list, so a damaged or altered download is never run.
    expected=$(awk -v file="$name.tar.gz" '$2 == file {print $1}' "$tmp/SHASUMS256.txt")
    actual=$(_source_sha256 "$tmp/$name.tar.gz")
    if [ -z "$expected" ] || [ "$expected" != "$actual" ]; then
        rm -rf "$tmp"
        fail "The Node download did not match its published checksum. Try again later."
    fi
    tar -xzf "$tmp/$name.tar.gz" -C "$tmp" || { rm -rf "$tmp"; fail "Could not unpack Node $NODE_VERSION."; }
    rm -rf "$NODE_DIR"
    mv "$tmp/$name" "$NODE_DIR" || { rm -rf "$tmp"; fail "Could not install Node at $NODE_DIR."; }
    rm -rf "$tmp"
    [ -x "$NODE" ] || fail "Expected Node at $NODE."
}

_source_build_web() {
    step "Building Floppy's web app"
    note "This takes a few minutes, and on a first installation downloads the web app's packages."
    # npm ci removes the previous node_modules, so an update always builds from
    # the locked packages. The build output (web/build) runs without them.
    # npm and Vite are chatty, so their output goes to a log, shown on failure.
    local build_log="$LOG_DIR/web-build.log"
    mkdir -p "$LOG_DIR"
    if ! ( cd "$WEB_DIR" && export PATH="$NODE_DIR/bin:$PATH" \
        && npm ci --no-audit --no-fund && npm run build ) >"$build_log" 2>&1; then
        tail -n 30 "$build_log" | tail -c 4000
        fail "Building the web app failed. The full output is in $build_log."
    fi
    [ -f "$WEB_DIR/build/index.js" ] || fail "Expected the built web app at $WEB_DIR/build."
}

_source_build_environment() {
    step "Installing Python and Floppy's dependencies"
    note "This takes a few minutes on a first installation."
    ( cd "$REPO_DIR" && "$UV" python install ) || fail "Could not install the Python version Floppy needs."
    ( cd "$REPO_DIR" && "$UV" sync --locked --no-default-groups ) \
        || fail "Dependency installation failed. The output above says which package could not be built."
    [ -x "$VENV_DIR/bin/python" ] || fail "Expected a virtual environment at $VENV_DIR."
}

_source_generate_secret() {
    local secret_path="$DATA_DIR/secret_key"
    if [ -s "$secret_path" ]; then
        note "Keeping the existing secret key."
        return 0
    fi
    # Same generation the container uses, written where only the owner can read
    # it, and referenced from the configuration by path so it is never printed.
    ( umask 077; "$VENV_DIR/bin/python" -c \
        'import pathlib, secrets, sys; pathlib.Path(sys.argv[1]).write_text(secrets.token_urlsafe(50))' \
        "$secret_path" ) || fail "Could not create the secret key at $secret_path."
    chmod 600 "$secret_path"
}

_source_write_env() {
    if [ -f "$ENV_FILE" ]; then
        note "Keeping the existing configuration at $ENV_FILE."
        return 0
    fi
    # Sourced by the service wrapper with 'set -a', so every value is quoted:
    # installation paths may contain spaces.
    write_private "$ENV_FILE" <<EOF
# Floppy installation settings. Edit, then restart Floppy.
TZ='$FLOPPY_TZ'
DEBUG='False'
ADMIN_ENABLED='False'
DEMO_ACCOUNT_ENABLED='False'
REGISTRATION='False'
ALLOWED_HOSTS='*'
SECRET_FILE='$DATA_DIR/secret_key'
FLOPPY_DATA_DIR='$DATA_DIR'
BACKUP_DIR='$BACKUP_DIR'
LOG_DIR='$LOG_DIR'
REDIS_URL='redis://127.0.0.1:$REDIS_PORT'
PYTHONPATH='$SRC_DIR'
DJANGO_SETTINGS_MODULE='config.settings'
EOF
    say "  $ENV_FILE"
}

_source_render_runtime() {
    step "Writing the service configuration"
    mkdir -p "$RUN_DIR"
    chmod 700 "$RUN_DIR"

    render_template "$TEMPLATE_DIR/redis.conf.tmpl" "$RUN_DIR/redis.conf" \
        "REDIS_PORT=$REDIS_PORT" \
        "REDIS_DIR=$REDIS_DIR"

    render_template "$TEMPLATE_DIR/nginx.install.conf.tmpl" "$RUN_DIR/nginx.conf" \
        "RUN_DIR=$RUN_DIR" \
        "LOG_DIR=$LOG_DIR" \
        "MIME_TYPES=$NGINX_MIME_TYPES" \
        "STATIC_ROOT=$STATIC_ROOT" \
        "BIND=$BIND_ADDRESS" \
        "PORT=$PORT" \
        "WEB_PORT=$WEB_PORT"

    render_template "$TEMPLATE_DIR/supervisord.install.conf.tmpl" "$RUN_DIR/supervisord.conf" \
        "RUN_DIR=$RUN_DIR" \
        "LOG_DIR=$LOG_DIR" \
        "REDIS_DIR=$REDIS_DIR" \
        "REDIS_SERVER=$REDIS_SERVER" \
        "NGINX=$NGINX_BIN" \
        "SRC_DIR=$SRC_DIR" \
        "VENV_DIR=$VENV_DIR" \
        "NODE=$NODE" \
        "WEB_DIR=$WEB_DIR" \
        "WEB_PORT=$WEB_PORT"

    render_template "$TEMPLATE_DIR/floppy-supervisord.tmpl" "$RUN_DIR/floppy-supervisord" \
        "ENV_FILE=$ENV_FILE" \
        "VENV_DIR=$VENV_DIR" \
        "SRC_DIR=$SRC_DIR" \
        "RUN_DIR=$RUN_DIR" \
        "LOG_DIR=$LOG_DIR"
    chmod 755 "$RUN_DIR/floppy-supervisord"

    say "  $RUN_DIR"

    "$NGINX_BIN" -t -c "$RUN_DIR/nginx.conf" -p "$RUN_DIR" >/dev/null 2>&1 \
        || warn "Nginx reported a problem with $RUN_DIR/nginx.conf. Run: $NGINX_BIN -t -c \"$RUN_DIR/nginx.conf\" -p \"$RUN_DIR\""
}

_source_prepare_django() {
    step "Preparing the database and static files"
    floppy_manage collectstatic --noinput >/dev/null || fail "Collecting static files failed."
    floppy_manage migrate --noinput || fail "Database migrations failed."
}

install_source() {
    # A dedicated loopback Redis, so a Redis already on this computer is never
    # reconfigured, restarted, or shared.
    REDIS_PORT=$(state_get REDIS_PORT || true)
    [ -n "$REDIS_PORT" ] || REDIS_PORT=$(first_free_port 6479)
    state_set REDIS_PORT "$REDIS_PORT"
    # The web app's loopback port, behind this installation's nginx.
    WEB_PORT=$(state_get WEB_PORT || true)
    [ -n "$WEB_PORT" ] || WEB_PORT=$(first_free_port 8002)
    state_set WEB_PORT "$WEB_PORT"

    source_install_packages
    source_locate_binaries
    _source_ensure_uv
    _source_build_environment
    _source_ensure_node
    _source_build_web
    _source_generate_secret
    _source_write_env
    _source_render_runtime
    _source_prepare_django

    step "Registering Floppy with this computer's service manager"
    source_register_service
}

# --- interface used by finish.sh -------------------------------------------

floppy_manage() {
    (
        set -a
        # shellcheck disable=SC1090
        . "$ENV_FILE"
        set +a
        cd "$SRC_DIR" || exit 1
        "$VENV_DIR/bin/python" manage.py "$@"
    )
}

supervisorctl_() {
    "$VENV_DIR/bin/supervisorctl" -c "$RUN_DIR/supervisord.conf" "$@"
}

floppy_restart_app() {
    supervisorctl_ restart gunicorn web celery celery-interactive celery-discover >/dev/null 2>&1 || true
}

floppy_diagnostics() {
    say "Process status:"
    supervisorctl_ status 2>&1 | tail -c 2000 || true
    say ""
    say "Last 40 lines from Gunicorn:"
    tail -n 40 "$LOG_DIR/gunicorn.log" 2>/dev/null | tail -c 6000 || true
    say ""
    say "Last 20 lines from the web app:"
    tail -n 20 "$LOG_DIR/web.log" 2>/dev/null | tail -c 3000 || true
    say ""
    say "Last 20 lines from Nginx:"
    tail -n 20 "$LOG_DIR/nginx-error.log" 2>/dev/null | tail -c 2000 || true
}

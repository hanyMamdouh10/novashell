#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="/opt/novashell"
BIN_PATH="/usr/local/bin/nova"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NOVA_HOME="${HOME}/.novashell"

echo "Installing NovaShell to ${INSTALL_DIR}..."
sudo rm -rf "${INSTALL_DIR}"
sudo mkdir -p "${INSTALL_DIR}" "${INSTALL_DIR}/default_plugins"
sudo cp -r "${SRC_DIR}/novashell" "${INSTALL_DIR}/"
[ -d "${SRC_DIR}/plugins" ] && sudo cp -r "${SRC_DIR}/plugins/"*.py "${INSTALL_DIR}/default_plugins/" 2>/dev/null || true

# Sync runtime core, plugins & video_studio into ~/.novashell without touching user secrets
mkdir -p "${NOVA_HOME}/core" "${NOVA_HOME}/plugins" "${NOVA_HOME}/video_studio/public/fonts" "${NOVA_HOME}/video_studio/src"
[ -d "${SRC_DIR}/core" ] && cp -r "${SRC_DIR}/core/"*.py "${NOVA_HOME}/core/" 2>/dev/null || true
[ -d "${SRC_DIR}/plugins" ] && cp -r "${SRC_DIR}/plugins/"*.py "${NOVA_HOME}/plugins/" 2>/dev/null || true
[ -f "${SRC_DIR}/video_studio/package.json" ] && cp "${SRC_DIR}/video_studio/package.json" "${SRC_DIR}/video_studio/tsconfig.json" "${NOVA_HOME}/video_studio/" 2>/dev/null || true
[ -f "${SRC_DIR}/video_studio/package-lock.json" ] && cp "${SRC_DIR}/video_studio/package-lock.json" "${NOVA_HOME}/video_studio/" 2>/dev/null || true
[ -f "${SRC_DIR}/video_studio/brand.example.json" ] && cp "${SRC_DIR}/video_studio/brand.example.json" "${NOVA_HOME}/video_studio/" 2>/dev/null || true
[ -d "${SRC_DIR}/video_studio/src" ] && cp -r "${SRC_DIR}/video_studio/src/"* "${NOVA_HOME}/video_studio/src/" 2>/dev/null || true
[ -d "${SRC_DIR}/video_studio/public/fonts" ] && cp -r "${SRC_DIR}/video_studio/public/fonts/"* "${NOVA_HOME}/video_studio/public/fonts/" 2>/dev/null || true

# Main NovaShell isolated venv
sudo python3 -m venv "${INSTALL_DIR}/.venv"
sudo "${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip -q
sudo "${INSTALL_DIR}/.venv/bin/pip" install google-genai rich python-dotenv pydantic -q

# Video Studio isolated Python 3.12 venv (for Whisper/OpenCV/CUDA compatibility)
if [ -f "${SRC_DIR}/requirements-studio.txt" ]; then
    echo "Setting up Video Studio isolated Python environment..."
    if command -v uv >/dev/null 2>&1; then
        uv venv --python 3.12 "${NOVA_HOME}/video_studio/.venv" 2>/dev/null || uv venv "${NOVA_HOME}/video_studio/.venv"
        uv pip install --python "${NOVA_HOME}/video_studio/.venv/bin/python" -r "${SRC_DIR}/requirements-studio.txt"
    else
        PY_BIN="$(command -v python3.12 || command -v python3.11 || command -v python3)"
        "${PY_BIN}" -m venv "${NOVA_HOME}/video_studio/.venv"
        "${NOVA_HOME}/video_studio/.venv/bin/pip" install --upgrade pip -q
        "${NOVA_HOME}/video_studio/.venv/bin/pip" install -r "${SRC_DIR}/requirements-studio.txt" -q
    fi
fi

# Install Remotion Node dependencies if needed
if [ -f "${NOVA_HOME}/video_studio/package.json" ] && [ ! -d "${NOVA_HOME}/video_studio/node_modules/remotion" ]; then
    echo "Installing Remotion dependencies..."
    (cd "${NOVA_HOME}/video_studio" && npm install)
fi

# Global executable wrapper
sudo tee "${BIN_PATH}" > /dev/null << 'WRAPPER'
#!/usr/bin/env bash
set -e
USER_PLUGINS="${HOME}/.novashell/plugins"
if [ ! -d "${USER_PLUGINS}" ] && [ -d "/opt/novashell/default_plugins" ]; then
    mkdir -p "${USER_PLUGINS}"
    cp -n /opt/novashell/default_plugins/*.py "${USER_PLUGINS}/" 2>/dev/null || true
fi
export PYTHONPATH="/opt/novashell:${PYTHONPATH:-}"
exec /opt/novashell/.venv/bin/python -m novashell.cli "$@"
WRAPPER

sudo chmod +x "${BIN_PATH}"
echo "Done! Run 'nova setup' or test Studio with:"
echo "  ${NOVA_HOME}/video_studio/.venv/bin/python ${NOVA_HOME}/core/video_studio_engine.py --probe-only"

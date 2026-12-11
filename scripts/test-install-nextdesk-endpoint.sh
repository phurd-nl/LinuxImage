#!/bin/bash
# Installs the NextDesk Endpoint Linux agent from the imaging host's per-laptop link file,
# with stub curl/systemctl/apt-get. The link is a capability (enrollment token in the path):
# it must never reach argv, the log, or a file left behind.
set -uo pipefail
cd "$(dirname "$0")/.."
REPO="$PWD"
TOKEN=ndt_TESTTOKEN
failures=0
BASE="$(mktemp -d)" || exit 1
trap 'rm -rf "$BASE"' EXIT
fail() { echo "FAIL: $*"; failures=$((failures+1)); }

new_case() {
  T="$(mktemp -d "$BASE/case.XXXXXX")" || exit 1
  mkdir -p "$T/bin" "$T/tmp" "$T/log"
  printf 'https://scale.test/api/v1/agent-install/linux/%s\n' "$TOKEN" > "$T/link"
  cat > "$T/bootstrap.sh" <<'EOF'
#!/bin/bash
set -euo pipefail
stat -c %a "$(dirname "$0")" > "$STUB_LOG/workdir-mode"
systemctl daemon-reload
systemctl enable nextdesk-agent.service
systemctl restart nextdesk-agent.service
systemctl is-active --quiet nextdesk-agent.service
echo bootstrap-ran > "$STUB_LOG/bootstrap"
EOF
  cat > "$T/bin/curl" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >> "$STUB_LOG/argv"
out=""
while [ $# -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; esac
  shift
done
cat > "$STUB_LOG/curl-stdin"
[ "${CURL_FAIL:-}" = 1 ] && exit 22
cp "$STUB_BOOTSTRAP" "$out"
EOF
  cat > "$T/bin/systemctl" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >> "$STUB_LOG/argv"
printf '%s\n' "$*" >> "$STUB_LOG/systemctl"
case "$1" in
  daemon-reload|enable) exit 0 ;;
  *) [ "${SYSTEMD_UP:-}" = 1 ] ;;
esac
EOF
  cat > "$T/bin/apt-get" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >> "$STUB_LOG/argv"
EOF
  chmod +x "$T/bin/"*
  export STUB_LOG="$T/log" STUB_BOOTSTRAP="$T/bootstrap.sh" TMPDIR="$T/tmp"
  unset CURL_FAIL SYSTEMD_UP
}

run_install() {
  ( PATH="$T/bin:$PATH"
    # shellcheck source=install-windows-agents.sh
    source "$REPO/scripts/install-windows-agents.sh"
    fetch_for_mac() {
      echo "$1" >> "$STUB_LOG/fetched"
      [ "$1" = nextdesk-endpoint-linux ] && [ -f "$T/link" ] && cp "$T/link" "$2"
    }
    systemd_running() { [ "${SYSTEMD_UP:-}" = 1 ]; }
    install_nextdesk_endpoint ) > "$T/out" 2>&1
}

no_secret_leak() {
  grep -q "$TOKEN" "$T/out" && fail "$1: link printed"
  grep -q "$TOKEN" "$T/log/argv" 2>/dev/null && fail "$1: link in a command line"
  [ -z "$(ls -A "$T/tmp")" ] || fail "$1: temp files left: $(ls -A "$T/tmp")"
}

new_case
run_install; rc=$?
[ "$rc" -eq 0 ] || fail "chroot: exit $rc: $(cat "$T/out")"
grep -qx nextdesk-endpoint-linux "$T/log/fetched" 2>/dev/null || fail "chroot: link file not fetched by name"
grep -q "url = \"https://scale.test/api/v1/agent-install/linux/$TOKEN\"" "$T/log/curl-stdin" 2>/dev/null || fail "chroot: curl did not get the link on stdin"
grep -q -- "--config -" "$T/log/argv" 2>/dev/null || fail "chroot: curl not given --config -"
[ -f "$T/log/bootstrap" ] || fail "chroot: bootstrap did not finish"
[ "$(cat "$T/log/workdir-mode" 2>/dev/null)" = 700 ] || fail "chroot: work dir not 700"
grep -qx "enable nextdesk-agent.service" "$T/log/systemctl" 2>/dev/null || fail "chroot: service not enabled"
grep -q "restart\|is-active" "$T/log/systemctl" 2>/dev/null && fail "chroot: restart/is-active reached systemctl"
no_secret_leak chroot
rm -rf "$T"

new_case
export SYSTEMD_UP=1
run_install; rc=$?
[ "$rc" -eq 0 ] || fail "live: exit $rc: $(cat "$T/out")"
grep -qx "restart nextdesk-agent.service" "$T/log/systemctl" 2>/dev/null || fail "live: service not restarted"
no_secret_leak live
rm -rf "$T"

new_case
rm "$T/link"
run_install; rc=$?
[ "$rc" -ne 0 ] || fail "missing link: exit 0"
grep -q "NextDesk Endpoint" "$T/out" || fail "missing link: no log line"
no_secret_leak "missing link"
rm -rf "$T"

new_case
export CURL_FAIL=1
run_install; rc=$?
[ "$rc" -ne 0 ] || fail "http 404: exit 0"
grep -q "NextDesk Endpoint" "$T/out" || fail "http 404: no log line"
[ -f "$T/log/bootstrap" ] && fail "http 404: bootstrap ran"
no_secret_leak "http 404"
rm -rf "$T"

new_case
printf '#!/bin/bash\nexit 3\n' > "$T/bootstrap.sh"
run_install; rc=$?
[ "$rc" -ne 0 ] || fail "bootstrap fails: exit 0"
grep -q "NextDesk Endpoint" "$T/out" || fail "bootstrap fails: no log line"
no_secret_leak "bootstrap fails"
rm -rf "$T"

new_case
( PATH="$T/bin:$PATH"
  source "$REPO/scripts/install-windows-agents.sh"
  unset WAZUH_REGISTRATION_PASSWORD
  fetch_for_mac() { return 1; }
  install_unifi() { :; }
  install_nextdesk_endpoint() { echo ran > "$STUB_LOG/nextdesk"; }
  main ) > "$T/out" 2>&1
[ -f "$T/log/nextdesk" ] || fail "no Wazuh password: NextDesk Endpoint step skipped"
rm -rf "$T"

new_case
( source "$REPO/scripts/imaging-firstboot.sh" || exit 1
  NEXTDESK_CREDENTIAL="$T/device-credential.json"
  PATH="$T/bin:$PATH"
  export SYSTEMD_UP=1
  nextdesk_endpoint_ready && echo "ready-without-credential"
  touch "$NEXTDESK_CREDENTIAL"
  nextdesk_endpoint_ready && echo "ready"
  export SYSTEMD_UP=0
  nextdesk_endpoint_ready && echo "ready-while-stopped"
  true ) > "$T/out" 2>&1
[ "$(cat "$T/out")" = ready ] || fail "first-boot readiness: $(cat "$T/out")"
rm -rf "$T"

leaked="$(git -C "$REPO" grep -l 'ndt_[A-Za-z0-9]' -- . ':!scripts/test-install-nextdesk-endpoint.sh' ':!PLAN.md' || true)"
[ -z "$leaked" ] || fail "enrollment token literal committed in: $leaked"

[ "$failures" -eq 0 ] || exit 1
echo "ok"

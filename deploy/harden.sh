#!/usr/bin/env bash
# Basic server hardening for Ubuntu/Debian. Run once, by hand (never automatically):
#
#   sudo ./deploy/harden.sh                      # firewall, fail2ban, automatic security updates
#   sudo ./deploy/harden.sh --allow 8080         # also keep extra public ports open (repeatable)
#   sudo ./deploy/harden.sh --ssh-keys-only      # also turn off SSH password login (only if a key is set up)
#
# It shows which ports are currently open to the internet and asks before turning the firewall on,
# so other services on this server aren't cut off by surprise.
set -euo pipefail

ALLOW=()
SSH_KEYS_ONLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --allow) ALLOW+=("$2"); shift 2 ;;
    --ssh-keys-only) SSH_KEYS_ONLY=1; shift ;;
    -y|--yes) YES=1; shift ;;
    *) echo "Unknown option $1" >&2; exit 1 ;;
  esac
done
[ "$(id -u)" -eq 0 ] || { echo "Run as root" >&2; exit 1; }
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

SSH_PORT="$(sshd -T 2>/dev/null | awk '/^port /{print $2; exit}')"; SSH_PORT="${SSH_PORT:-22}"

say "Ports currently reachable from outside (not localhost)"
ss -ltnH | awk '{print $4}' | grep -vE '^(127\.|\[::1\])' | sed -E 's/.*:([0-9]+)$/\1/' | sort -un | tr '\n' ' '; echo
echo "Firewall will allow: SSH ($SSH_PORT), 80, 443${ALLOW[*]:+, ${ALLOW[*]}}. Everything else from outside is blocked."
echo "(Docker-published ports bypass ufw; this project only publishes 80/443 via Caddy.)"
if [ -z "${YES:-}" ]; then
  read -r -p "Continue? [y/N] " a; [ "$a" = y ] || [ "$a" = Y ] || { echo "Cancelled"; exit 1; }
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ufw fail2ban unattended-upgrades >/dev/null

say "Firewall (ufw)"
ufw default deny incoming >/dev/null
ufw default allow outgoing >/dev/null
ufw allow "$SSH_PORT/tcp" >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null
for p in "${ALLOW[@]}"; do ufw allow "$p" >/dev/null; done
ufw --force enable >/dev/null
ufw status | sed 's/^/    /'

say "fail2ban (blocks repeated SSH password guessing)"
cat > /etc/fail2ban/jail.d/porshi-sshd.local <<EOF
[sshd]
enabled = true
port = $SSH_PORT
maxretry = 5
findtime = 10m
bantime = 1h
EOF
systemctl enable --now fail2ban >/dev/null 2>&1
systemctl restart fail2ban

say "Automatic security updates"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
systemctl enable --now unattended-upgrades >/dev/null 2>&1 || true

say "SSH"
if [ "$SSH_KEYS_ONLY" -eq 1 ]; then
  if ! find /root/.ssh /home/*/.ssh -name authorized_keys -size +0 2>/dev/null | grep -q .; then
    echo "    No SSH key found in any authorized_keys — NOT disabling password login (you'd be locked out)."
    echo "    Add your key first:  ssh-copy-id root@<server>   then run this again with --ssh-keys-only"
  else
    cat > /etc/ssh/sshd_config.d/99-porshi-hardening.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
EOF
    sshd -t && (systemctl reload ssh 2>/dev/null || systemctl reload sshd)
    echo "    Password login turned off; key login only. Keep this terminal open and test a new SSH login now."
  fi
else
  echo "    Password login unchanged. Recommended once you have an SSH key: re-run with --ssh-keys-only"
fi
say "Done"

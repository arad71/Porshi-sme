#!/usr/bin/env bash
# First-time (and repeatable) production deploy. Run on the server, as root, from the repo folder:
#
#   sudo ./deploy/deploy.sh                       # uses dokan.porshi.tech
#   sudo DOMAIN=example.com ./deploy/deploy.sh    # another domain
#   sudo WEB_PORT=9090 ./deploy/deploy.sh         # choose the local port (default: first free from 8080)
#
# What it does:
#   1. installs Docker if missing
#   2. creates .env with random database password and JWT secret (only if .env doesn't exist)
#   3. checks the domain's DNS points at this server
#   4. HTTPS: if ports 80/443 are free, runs Caddy (automatic Let's Encrypt certificate);
#      if another web server already uses them, keeps the site on 127.0.0.1:<WEB_PORT> and prints
#      the config to add to that web server
#   5. builds and starts everything, waits for the health check
#   6. daily database backup (02:30; 14 days here, 30 days off-site if configured)
#      and a monthly test that the newest backup really restores
#
# Server hardening (firewall, fail2ban, SSH) is separate and run by hand: deploy/harden.sh
set -euo pipefail

cd "$(dirname "$0")/.."
REPO_DIR="$(pwd)"
DOMAIN="${DOMAIN:-dokan.porshi.tech}"

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m!!  %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mxx  %s\033[0m\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run as root (sudo ./deploy/deploy.sh)"

# ---------------------------------------------------------------- 1. Docker
if ! command -v docker >/dev/null 2>&1; then
  say "Installing Docker (official convenience script from get.docker.com)"
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null 2>&1 || die "Docker Compose plugin missing (apt install docker-compose-plugin)"
systemctl enable --now docker >/dev/null 2>&1 || true

# ---------------------------------------------------------------- 2. .env
set_env() {  # set_env KEY VALUE  (add or replace)
  if grep -q "^$1=" .env 2>/dev/null; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi
}
if [ ! -f .env ]; then
  say "Creating .env with new random secrets"
  umask 077
  cat > .env <<EOF
DOMAIN=$DOMAIN
DB_PASSWORD=$(openssl rand -hex 24)
JWT_SECRET=$(openssl rand -hex 48)
CORS_ORIGINS=https://$DOMAIN

# SMS: "console" only logs. Set "http" + gateway details to really send (see README).
SMS_PROVIDER=console
SMS_HTTP_URL=
SMS_API_KEY=
SMS_SENDER_ID=
EOF
  chmod 600 .env
else
  say "Keeping existing .env (secrets unchanged)"
  set_env DOMAIN "$DOMAIN"
fi
# settings added by later versions: fill in on existing servers, never overwrite
envget() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
if [ -z "$(envget APP_DB_PASSWORD)" ]; then
  set_env APP_DB_PASSWORD "$(openssl rand -hex 24)"
  echo "    added APP_DB_PASSWORD (restricted database role for the API)"
fi
for k in BACKUP_S3_PROVIDER BACKUP_S3_ENDPOINT BACKUP_S3_BUCKET BACKUP_S3_ACCESS_KEY BACKUP_S3_SECRET_KEY; do
  grep -q "^$k=" .env || echo "$k=" >> .env
done
grep -q "^BACKUP_S3_PREFIX=" .env || echo "BACKUP_S3_PREFIX=porshi-sme" >> .env
chmod 600 .env


# ---------------------------------------------------------------- 3. DNS check
say "Checking DNS for $DOMAIN"
SERVER_IP="$(curl -4 -fsS --max-time 10 https://api.ipify.org || true)"
DNS_IP="$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}' || true)"
echo "    this server : ${SERVER_IP:-unknown}"
echo "    $DOMAIN : ${DNS_IP:-not found}"
DNS_OK=1
if [ -z "$DNS_IP" ]; then
  DNS_OK=0
  warn "$DOMAIN has no DNS record yet. Add an A record:  dokan  ->  ${SERVER_IP:-<server IP>}"
elif [ -n "$SERVER_IP" ] && [ "$DNS_IP" != "$SERVER_IP" ]; then
  DNS_OK=0
  warn "$DOMAIN points to $DNS_IP, not this server ($SERVER_IP). Fix the A record (Cloudflare: set to 'DNS only' / grey cloud)."
fi
[ -n "$SERVER_IP" ] && set_env SERVER_IP "$SERVER_IP"

# shop websites live at <shop>.$DOMAIN, which needs a wildcard record
PROBE="dns-check-$RANDOM.$DOMAIN"
WILD_IP="$(getent ahostsv4 "$PROBE" | awk 'NR==1{print $1}' || true)"
if [ -z "$WILD_IP" ]; then
  warn "Shop websites need a wildcard DNS record:  *.${DOMAIN%%.*}  ->  ${SERVER_IP:-<server IP>}   (type A)"
  warn "Until then shop sites still work at https://$DOMAIN/s/<shop-name>/"
elif [ -n "$SERVER_IP" ] && [ "$WILD_IP" != "$SERVER_IP" ]; then
  warn "*.$DOMAIN points to $WILD_IP, not this server ($SERVER_IP)"
else
  echo "    *.$DOMAIN : $WILD_IP (shop websites OK)"
fi

# ---------------------------------------------------------------- 4. local port
port_busy() { ss -ltnH "sport = :$1" 2>/dev/null | grep -q . ; }
service_running() { docker compose ps --status running --services 2>/dev/null | grep -qx "$1"; }
caddy_running() { service_running caddy; }

# Port the site listens on locally (127.0.0.1 only). Reuse the saved one if it's ours or still free,
# otherwise pick the first free port from 8080 up.
SAVED_PORT="$(grep -E '^WEB_PORT=' .env | cut -d= -f2 || true)"
WANT_PORT="${WEB_PORT:-$SAVED_PORT}"
PORT=""
if [ -n "$WANT_PORT" ]; then
  if { [ "$WANT_PORT" = "$SAVED_PORT" ] && service_running web; } || ! port_busy "$WANT_PORT"; then
    PORT="$WANT_PORT"
  elif [ -n "${WEB_PORT:-}" ]; then
    die "Port $WEB_PORT is already in use. Pick another: sudo WEB_PORT=<port> ./deploy/deploy.sh"
  fi
fi
if [ -z "$PORT" ]; then
  for p in $(seq 8080 8199); do
    if ! port_busy "$p"; then PORT="$p"; break; fi
  done
  [ -n "$PORT" ] || die "No free port between 8080 and 8199. Set one: sudo WEB_PORT=<port> ./deploy/deploy.sh"
fi
set_env WEB_PORT "$PORT"
say "Site will listen locally on 127.0.0.1:$PORT"

# ---------------------------------------------------------------- 5. HTTPS mode

if caddy_running || { ! port_busy 80 && ! port_busy 443; }; then
  MODE=caddy
  set_env COMPOSE_FILE "docker-compose.yml:docker-compose.caddy.yml"
  say "Ports 80/443 free: Caddy will serve https://$DOMAIN with an automatic certificate"
  [ "$DNS_OK" -eq 1 ] || warn "Certificate will only be issued once DNS points here. Caddy keeps retrying; re-run this script after fixing DNS if needed."
else
  MODE=proxy
  set_env COMPOSE_FILE "docker-compose.yml"
  say "Another web server already uses port 80/443 — add this site to it (see the end of this output)"
fi

# ---------------------------------------------------------------- 6. build + start
say "Building and starting (first build takes several minutes)"
docker compose up -d --build --remove-orphans

# Caddy reads its config file only when its container starts, and `up -d` doesn't recreate it when just
# the mounted Caddyfile changed (e.g. after git pull). Recreate it when the file differs from last time.
# Certificates live in a volume, so this only causes a few seconds' pause.
if [ "$MODE" = caddy ]; then
  CADDY_SUM="$(sha256sum deploy/Caddyfile | cut -d' ' -f1)"
  if [ "$CADDY_SUM" != "$(cat .caddyfile.sha 2>/dev/null || true)" ]; then
    say "Caddy configuration changed: restarting Caddy"
    docker compose up -d --force-recreate --no-deps caddy
    echo "$CADDY_SUM" > .caddyfile.sha
  fi
fi

say "Waiting for the API to become healthy"
for _ in $(seq 1 60); do
  if curl -fsS --max-time 3 "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then OK=1; break; fi
  sleep 3
done
[ "${OK:-0}" -eq 1 ] || { docker compose logs --tail 50 api web; die "Site did not come up on 127.0.0.1:$PORT — see logs above"; }
echo "    OK: http://127.0.0.1:$PORT/api/health"

# ---------------------------------------------------------------- 7. backups
chmod +x deploy/*.sh
{
  echo "30 2 * * * root $REPO_DIR/deploy/backup.sh >> /var/log/porshi-sme-backup.log 2>&1"
  echo "30 3 1 * * root $REPO_DIR/deploy/restore-test.sh >> /var/log/porshi-sme-backup.log 2>&1"
} > /etc/cron.d/porshi-sme-backup
say "Daily backup (02:30, /var/backups/porshi-sme) and monthly restore test installed"
if [ -z "$(envget BACKUP_S3_BUCKET)" ]; then
  warn "Off-site backups not configured yet: fill BACKUP_S3_* in .env (README: Backups), then run deploy/backup.sh"
fi
# ---------------------------------------------------------------- done
# Behind the server's own nginx: keep shop addresses (<shop>.$DOMAIN, shops' own domains) working with HTTPS
if [ "$MODE" = proxy ] && systemctl is-active --quiet nginx 2>/dev/null; then
  if ! command -v certbot >/dev/null 2>&1; then
    say "Installing certbot (certificates for shop addresses)"
    apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq certbot >/dev/null
  fi
  say "Shop addresses on your nginx: site + certificate"
  ./deploy/nginx-shop-certs.sh || warn "Shop address setup didn't finish; it retries every 10 minutes (log: /var/log/porshi-sme-shops.log)"
  echo "*/10 * * * * root $REPO_DIR/deploy/nginx-shop-certs.sh >> /var/log/porshi-sme-shops.log 2>&1" > /etc/cron.d/porshi-sme-shops
  echo "    new shop websites get HTTPS automatically within 10 minutes"
fi

if [ "$MODE" = proxy ]; then
  cat <<EOF

Your server already has a web server on port 80/443. Add this site to it, then reload it.
(Shop addresses like <shop>.$DOMAIN are handled automatically when your web server is nginx;
see deploy/nginx-shop-certs.sh. For Caddy on the host, use the Caddy lines below.)

  --- nginx (e.g. /etc/nginx/sites-available/$DOMAIN) ---
  server {
      listen 80;
      server_name $DOMAIN;   # shop subdomains: deploy/nginx-shop-certs.sh
      client_max_body_size 5m;
      location / {
          proxy_pass http://127.0.0.1:$PORT;
          proxy_set_header Host \$host;
          proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
          proxy_set_header X-Forwarded-Proto \$scheme;
      }
  }
  then:  ln -s /etc/nginx/sites-available/$DOMAIN /etc/nginx/sites-enabled/ && nginx -t && systemctl reload nginx
         certbot --nginx -d $DOMAIN          # free HTTPS certificate

  --- Caddy already installed on the host (/etc/caddy/Caddyfile) ---
  $DOMAIN {
      reverse_proxy 127.0.0.1:$PORT
  }
  https:// {
      tls { on_demand }
      reverse_proxy 127.0.0.1:$PORT
  }
  # plus in the global options block:  on_demand_tls { ask http://127.0.0.1:$PORT/api/public/tls-check }
  then:  systemctl reload caddy

EOF
fi

# ---------------------------------------------------------------- platform admin
if [ -z "$(docker compose exec -T api python -m app.admin_cli list 2>/dev/null | tr -d '[:space:]')" ]; then
  warn "No platform admin yet. Create yours (asks for name, mobile number and password):"
  echo "      cd $REPO_DIR && docker compose exec api python -m app.admin_cli create"
fi

say "Done"
echo "    Website : https://$DOMAIN"
echo "    Web app : https://$DOMAIN/app/"
echo "    API docs: https://$DOMAIN/api/docs"
echo "    Admin   : https://$DOMAIN/admin/"
echo "    Update later with: sudo ./deploy/update.sh"

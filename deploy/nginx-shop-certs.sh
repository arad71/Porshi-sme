#!/usr/bin/env bash
# For servers where the host's own nginx (not this project's Caddy) owns ports 80/443.
#
# Keeps shop websites working on their own addresses:
#   * an nginx site (managed by this script) that sends <shop>.$DOMAIN and shops' own domains to the app
#   * ONE Let's Encrypt certificate ("porshi-shops") covering every live shop address; when a shop switches
#     its website on (or adds its own domain) the certificate is extended on the next run
#
# Installed by deploy.sh as a cron job (every 10 minutes). Safe to run by hand: sudo ./deploy/nginx-shop-certs.sh
# Your existing nginx sites are not touched. Every change is checked with `nginx -t` before nginx is reloaded,
# and the previous file is restored if the check fails.
set -euo pipefail
cd "$(dirname "$0")/.."

envget() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
DOMAIN="$(envget DOMAIN)"
PORT="$(envget WEB_PORT)"; PORT="${PORT:-8080}"
SERVER_IP="$(envget SERVER_IP)"
CERT=porshi-shops
LIVE="/etc/letsencrypt/live/$CERT"
WEBROOT=/var/www/porshi-acme
STATE=.shop-certs.list
log() { echo "$(date -Is) nginx-shop-certs: $*"; }

[ -n "$DOMAIN" ] || { log "DOMAIN missing in .env"; exit 1; }
command -v nginx >/dev/null || { log "nginx not installed"; exit 1; }
command -v certbot >/dev/null || { log "certbot not installed (apt install certbot)"; exit 1; }

if [ -d /etc/nginx/sites-available ] && [ -d /etc/nginx/sites-enabled ]; then
  SITE=/etc/nginx/sites-available/porshi-shops
  LINK=/etc/nginx/sites-enabled/porshi-shops
else
  SITE=/etc/nginx/conf.d/porshi-shops.conf
  LINK=""
fi
mkdir -p "$WEBROOT"

# ---- every live shop address, from the database ----
mapfile -t ROWS < <(docker compose exec -T db psql -U sme -d sme -At -F ' ' -c \
  "SELECT s.slug, coalesce(s.custom_domain, '') FROM shop_sites s JOIN businesses b ON b.id = s.business_id
   WHERE s.enabled AND b.active ORDER BY s.business_id" 2>/dev/null || true)

resolves_here() {  # only names whose DNS already points at this server, or Let's Encrypt fails the whole request
  local ip; ip="$(getent ahostsv4 "$1" | awk 'NR==1{print $1}')"
  [ -n "$ip" ] && { [ -z "$SERVER_IP" ] || [ "$ip" = "$SERVER_IP" ]; }
}

NAMES=()        # names that go on the certificate
CUSTOM=()       # shops' own domains (nginx needs them listed explicitly)
for row in "${ROWS[@]}"; do
  slug="${row%% *}"; custom="${row#* }"; [ "$custom" = "$row" ] && custom=""
  [ -n "$slug" ] && resolves_here "$slug.$DOMAIN" && NAMES+=("$slug.$DOMAIN")
  if [ -n "$custom" ]; then
    for h in "$custom" "www.$custom"; do
      if resolves_here "$h"; then NAMES+=("$h"); CUSTOM+=("$h"); fi
    done
  fi
done
if [ "${#NAMES[@]}" -gt 100 ]; then
  log "more than 100 shop addresses: only the first 100 get HTTPS (Let's Encrypt limit per certificate)"
  NAMES=("${NAMES[@]:0:100}")
fi
WANT="$(printf '%s\n' "${NAMES[@]}" | sort)"

# ---- nginx site ----
write_site() {  # $1 = with_tls (yes/no)
  local names="*.$DOMAIN ${CUSTOM[*]}"
  local proxy="
    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        client_max_body_size 5m;
    }"
  {
    echo "# Managed by porshi-sme deploy/nginx-shop-certs.sh: rewritten automatically, don't edit."
    echo "server {"
    echo "    listen 80;"
    echo "    server_name $names;"
    echo "    location /.well-known/acme-challenge/ { root $WEBROOT; }"
    if [ "$1" = yes ]; then
      echo "    location / { return 301 https://\$host\$request_uri; }"
    else
      echo "$proxy"
    fi
    echo "}"
    if [ "$1" = yes ]; then
      echo "server {"
      echo "    listen 443 ssl;"
      echo "    server_name $names;"
      echo "    ssl_certificate $LIVE/fullchain.pem;"
      echo "    ssl_certificate_key $LIVE/privkey.pem;"
      echo "$proxy"
      echo "}"
    fi
  } > "$SITE.new"
}

apply_site() {  # install $SITE.new; keep the old file if nginx rejects the new one
  if [ -f "$SITE" ] && cmp -s "$SITE" "$SITE.new"; then rm -f "$SITE.new"; return 0; fi
  [ -f "$SITE" ] && cp "$SITE" "$SITE.bak"
  mv "$SITE.new" "$SITE"
  [ -n "$LINK" ] && ln -sfn "$SITE" "$LINK"
  if nginx -t >/dev/null 2>&1; then
    systemctl reload nginx
    log "nginx site updated ($SITE)"
  else
    log "nginx rejected the new config; restoring the previous one"
    nginx -t 2>&1 | tail -3 || true
    if [ -f "$SITE.bak" ]; then mv "$SITE.bak" "$SITE"; else rm -f "$SITE"; [ -n "$LINK" ] && rm -f "$LINK"; fi
    return 1
  fi
}

HAVE_CERT=no
[ -f "$LIVE/fullchain.pem" ] && HAVE_CERT=yes

# 1. make sure nginx answers for shop addresses (plain HTTP until the certificate exists) and serves the challenge
write_site "$HAVE_CERT"
apply_site

# 2. (re)issue the certificate when the set of live shop addresses changed
if [ "${#NAMES[@]}" -eq 0 ]; then
  log "no live shop addresses yet"
  exit 0
fi
if [ "$HAVE_CERT" = yes ] && [ "$WANT" = "$(cat "$STATE" 2>/dev/null || true)" ]; then
  exit 0  # nothing new; certbot's own timer handles renewals
fi
ARGS=()
for n in "${NAMES[@]}"; do ARGS+=(-d "$n"); done
log "requesting certificate for ${#NAMES[@]} address(es): ${NAMES[*]}"
if certbot certonly --webroot -w "$WEBROOT" --cert-name "$CERT" "${ARGS[@]}" \
     --non-interactive --agree-tos --register-unsafely-without-email --expand --keep-until-expiring \
     --deploy-hook "systemctl reload nginx" >/dev/null 2>&1; then
  echo "$WANT" > "$STATE"
  write_site yes
  apply_site
  log "HTTPS ready for: ${NAMES[*]}"
else
  log "certbot failed; details: sudo tail -50 /var/log/letsencrypt/letsencrypt.log"
  exit 1
fi

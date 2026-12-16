# Hosting HeatVision AI on your VPS (beginner guide)

You only install **Docker** on the server. Docker builds and runs everything else (Python, Node.js,
the web server and HTTPS). You do **not** need to install any programming language.

**What you need**
- A VPS running Ubuntu 22.04/24.04 (or Debian 12), with at least **2 GB RAM** and 20 GB disk.
- The VPS IP address and its root (or sudo) login.
- Your project `.env` file (on your computer).
- A domain name **or** a free `sslip.io` name (see step 1).

---

## Step 1: Choose the web address

**Option A: you own a domain.** In your domain's DNS settings, add an **A record**, for example
`heat` pointing to your VPS IP. Your site will be `heat.yourdomain.com`.

**Option B: no domain (free).** Use `sslip.io`, which needs no setup. If your VPS IP is `203.0.113.5`,
your address is `203-0-113-5.sslip.io` (the IP with dashes). HTTPS works with it too.

## Step 2: Log in to the VPS

From your computer's terminal:

```bash
ssh root@YOUR_VPS_IP
```

## Step 3: Install Docker (one command) and a firewall

```bash
curl -fsSL https://get.docker.com | sh
apt-get install -y git ufw
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

If the VPS has only 1–2 GB RAM, add swap memory, because building the website needs memory:

```bash
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

## Step 4: Get the code

```bash
cd /opt
git clone -b phases-1-6 https://github.com/nngeek195/HeatVision-AI.git heatvision
cd heatvision
```

## Step 5: Put your `.env` on the server

Run this **on your own computer** (not on the VPS), from the project folder:

```bash
scp .env root@YOUR_VPS_IP:/opt/heatvision/.env
```

Then, **on the VPS**, add your web address from step 1 and lock the file:

```bash
cd /opt/heatvision
echo 'SITE_DOMAIN=heat.yourdomain.com' >> .env      # or 203-0-113-5.sslip.io
chmod 600 .env
```

Optional limits on FortyGuard credit use. By default there is **no daily limit**. The 100,000-credit
reserve floor and the per-visitor hourly limit (12 new maps) always apply:

```bash
echo 'CREDIT_DAILY_CAP=84400' >> .env              # optional: max credits per day (about 20 maps)
echo 'LIVE_JOBS_PER_IP_PER_HOUR=3' >> .env         # optional: fewer new maps per visitor per hour
```

## Step 6: Start it

```bash
docker compose -f docker-compose.vps.yml up -d --build
```

The first build takes 5–15 minutes. Then open `https://YOUR_ADDRESS` in a browser.

Check that it works:

```bash
docker compose -f docker-compose.vps.yml ps          # all services "running"/"healthy"
curl https://YOUR_ADDRESS/health/ready               # {"status":"ready",...}
```

Share `https://YOUR_ADDRESS` with others. No login is needed.

---

## Everyday commands (run inside /opt/heatvision)

| Task | Command |
|---|---|
| See logs | `docker compose -f docker-compose.vps.yml logs -f --tail 100` |
| Restart | `docker compose -f docker-compose.vps.yml restart` |
| Stop | `docker compose -f docker-compose.vps.yml down` (keeps reports and certificates) |
| Update to new code | `git pull && docker compose -f docker-compose.vps.yml up -d --build` |
| Change a key in `.env` | edit `.env` (`nano .env`), then `docker compose -f docker-compose.vps.yml up -d` |
| Free disk space | `docker image prune -f` |

The app restarts automatically after a VPS reboot.

## Problems?

- **The site doesn't open or shows a certificate error:** check that the DNS A record points to the VPS IP
  (it can take a few minutes) and that ports 80/443 are open. Run
  `docker compose -f docker-compose.vps.yml logs caddy`.
- **The build stops with "killed":** there is not enough memory. Add the swap from step 3.
- **The assistant says "temporarily unavailable":** check the Claude key and credit, using
  `docker compose -f docker-compose.vps.yml logs backend`.
- **You changed `SITE_DOMAIN`:** rebuild with `up -d --build`, because the address is built into the website.

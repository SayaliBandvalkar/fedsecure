# 🛡️ FedSecure — Privacy-Preserving Intrusion Detection System

A full-stack Django web application that simulates **Federated Learning** for intrusion detection across distributed network nodes — without sharing raw data.

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10 – 3.14
- pip
- PostgreSQL (running locally, or any server you can reach)

### Database setup (do this first)
1. Create an empty database, e.g. `createdb -U postgres fedsecure` (or in pgAdmin)
2. Copy `.env.example` to `.env`
3. In `.env`, set `DATABASE_URL=postgres://USER:PASSWORD@localhost:5432/fedsecure`

#### Moving data from an old SQLite `db.sqlite3` (optional)
If you have data in an old SQLite file that you want to keep:
```bash
# 1. With DATABASE_URL pointing at the old file, export the data
DATABASE_URL=sqlite:///db.sqlite3 python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e sessions -o data.json
# 2. With DATABASE_URL in .env pointing at PostgreSQL, create the tables and import
python manage.py migrate
python manage.py loaddata data.json
```
(On Windows, run `set DATABASE_URL=sqlite:///db.sqlite3` first, then the `dumpdata` command without the prefix, then `set DATABASE_URL=` to clear it.)

### Option A: One-Command Setup (Linux/Mac)
```bash
chmod +x setup.sh
./setup.sh
```

### Option B: One-Command Setup (Windows)
```
Double-click: setup_windows.bat
```

### Option C: Manual Setup
```bash
# 1. Create virtual environment
python3 -m venv venv

# Linux/Mac:
source venv/bin/activate

# Windows:
venv\Scripts\activate.bat

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create database tables
python manage.py migrate

# 4. Seed demo data (clients, rounds, logs)
python manage.py seed_data

# 5. Start server
python manage.py runserver
```

Then open: **http://127.0.0.1:8000/**

---

## 🐳 Run with Docker (app + PostgreSQL together)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/). No Python or PostgreSQL install required.

```bash
# 1. Create your settings file and change every "change-this" value in it
copy docker.env.example docker.env        # Windows
cp docker.env.example docker.env          # Linux / Mac

# 2. Build and start (first time takes a few minutes)
docker compose up --build
```

- Login (everyone): http://localhost:8000/login/
- Admin panel: sign in at http://localhost:8000/login/ with `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `docker.env`
- Stop: `Ctrl + C`, or `docker compose down`. Data is kept in the `pgdata` volume
  (`docker compose down -v` deletes it).
- Check the database: `docker compose exec web python manage.py check_db`

**Notes**
- `docker.env` holds your passwords. It is ignored by git and is **not** copied into the image (`.dockerignore`).
- On a live site (`DEBUG=False`) the demo passwords are never used: if `ADMIN_PASSWORD` /
  `ANALYST_PASSWORD` are not set, those accounts are simply not created.
- **Render, one click:** this repo includes `render.yaml`. On render.com choose **New → Blueprint**, pick this
  repository, enter `ADMIN_PASSWORD` and `ANALYST_PASSWORD`, and click **Apply**. Render creates the website and a
  free PostgreSQL database and gives you a public `https://….onrender.com` link. With `SHOW_DEMO_LOGIN=True` the
  login page shows the analyst login so visitors can try the app (the admin login is never shown).
- **Render by hand** (or any host with a `DATABASE_URL`): deploy the `Dockerfile`, then set `DATABASE_URL`, `SECRET_KEY`,
  `ADMIN_PASSWORD`, `ANALYST_PASSWORD`. The port, https and host name are picked up automatically on Render.
  On other https hosts also set `BEHIND_HTTPS_PROXY=True`, `ALLOWED_HOSTS=your.domain` and
  `CSRF_TRUSTED_ORIGINS=https://your.domain`.

---

## 🔑 Login Credentials

| Role    | Username | Password   |
|---------|----------|------------|
| Admin   | admin    | admin123   |
| Analyst | analyst  | analyst123 |

- **Everyone signs in on one page:** http://127.0.0.1:8000/login/
  - the **admin** goes straight to the Admin Panel (full control: add, edit, delete);
  - **analysts / clients** go to the app dashboard and are **view-only**: they can see everything,
    but Simulate Attack, Add Node and Run Training are hidden, and the server refuses those actions.

### 🛠️ Admin panel (admin only)
- Only the **admin** (superuser) account can open the admin panel. For analysts, clients and logged-out
  visitors every `/admin/` page shows "Page not found" (the old `/admin/login/` address now sends you to `/login/`).
- Admin accounts are hidden from the **Users** list (so they can't be edited or deleted by mistake);
  change the admin password with **🔑 Change Password** in the top bar.
- After logging out (app or admin panel), pages are not kept by the browser, so **Back** returns to the login page.
- From the admin panel you can **add, edit and delete** client nodes, attack logs, federated rounds,
  model performance, training sessions and users. Every change is saved straight to PostgreSQL.
- Same design as the FedSecure app: sidebar menu, top bar, stat cards, coloured severity badges and status dots.
- Extras: search boxes, filters, date navigation and bulk actions (tick rows, then e.g. set selected nodes
  Offline or set selected logs to Critical / High / Medium / Low).
- Open it by signing in as `admin` on the normal login page (`/login/`).
- Adding a **Training session** with status *Pending* starts federated training immediately.

### ✅ Check the database
```bash
python manage.py check_db
```
Shows which database you're connected to, how many rows each table holds, and tests that saving,
updating and deleting work (the test row is removed afterwards).

---

## 🌐 Application Pages

| Page | URL | Description |
|------|-----|-------------|
| Login | `/login/` | Authentication |
| Dashboard | `/dashboard/` | Overview: stats, charts, live alerts |
| Client Nodes | `/clients/` | View all federated nodes + network diagram |
| FL Training Monitor | `/training/` | Run training rounds, see convergence |
| Intrusion Detection | `/detection/` | Test traffic samples for attacks |
| Attack Logs | `/logs/` | Browse all detected intrusions |
| Model Performance | `/performance/` | Accuracy, precision, recall, confusion matrix |
| Admin | `/admin/` | Django admin (superuser only) |

---

## 🧠 How Federated Learning Works (in this app)

```
┌─────────────┐    model updates only    ┌─────────────────┐
│  Hospital   │ ─────────────────────►  │                 │
│  Node Alpha │ ◄─────────────────────  │   FL Server     │
└─────────────┘    global model          │  (FedAvg)       │
                                         │                 │
┌─────────────┐    model updates only    │                 │
│  Bank       │ ─────────────────────►  │                 │
│  Node Beta  │ ◄─────────────────────  └─────────────────┘
└─────────────┘    global model
```

1. **Local Training**: Each client trains on its own network data
2. **Gradient Sharing**: Only model gradients (not raw data) are sent to server
3. **FedAvg Aggregation**: Server averages updates weighted by sample count
4. **Global Model**: Updated model is pushed back to all clients
5. **Privacy Preserved**: Raw network traffic never leaves each node

---

## 📁 Project Structure

```
fedsecure/
├── manage.py                    # Django entry point
├── requirements.txt             # Python dependencies
├── setup.sh                     # Linux/Mac quick setup
├── setup_windows.bat            # Windows quick setup
├── .env.example                 # Template for .env (DATABASE_URL, DEBUG)
├── Dockerfile / docker-compose.yml / docker.env.example   # Docker setup
│
├── fedsecure/                   # Django project config
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── core/                        # Main application
│   ├── models.py                # Database models
│   ├── views.py                 # Page & API views
│   ├── urls.py                  # URL routing
│   ├── admin.py                 # Admin config
│   ├── federated.py             # FL simulation engine
│   └── management/commands/
│       └── seed_data.py         # Demo data seeder
│
├── templates/core/              # HTML templates
│   ├── base.html                # Layout with sidebar
│   ├── login.html
│   ├── dashboard.html
│   ├── clients.html
│   ├── federated_training.html
│   ├── intrusion_detection.html
│   ├── attack_logs.html
│   └── performance.html
│
└── static/                      # CSS, JS assets
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django 5.2 LTS (Python 3.10 – 3.14) |
| Database | PostgreSQL |
| Frontend | HTML5 + CSS3 + JavaScript |
| Charts | Chart.js 4.4 |
| Fonts | Space Grotesk + JetBrains Mono |
| FL Engine | Custom Python simulation (federated.py) |

---

## 📊 Attack Types Detected

- **DoS** — Denial of Service (high volume traffic)
- **Port Scan** — Reconnaissance (many ports, low bytes)
- **Brute Force** — Repeated auth attempts (SSH/RDP ports)
- **Botnet** — C&C communication (IRC ports)
- **SQL Injection** — Database attack patterns
- **XSS** — Web-based cross-site scripting

---

## 🔒 Privacy Features

- Raw network traffic **never leaves** the client node
- Only **gradient updates** (model weights) are transmitted
- FedAvg aggregation runs on the central server
- Differential privacy noise simulation built-in
- No central data lake required

---

## 🧪 How to Use

1. **Login** at `/login/` with `admin / admin123`
2. **Dashboard** shows overview of the FL-IDS system
3. **Clients** page shows all participant nodes and network topology
4. **Training** page — click "Start Federated Training" to run rounds
5. **Detection** — test traffic samples using quick presets (DoS, Port Scan, etc.)
6. **Logs** — filter and browse all detected intrusions
7. **Performance** — review confusion matrix and ML metrics

---

## 📝 Notes

- The FL simulation is educational — it doesn't require TensorFlow/PyTorch
- The detection engine uses heuristic scoring to simulate ML predictions
- All data is stored in the PostgreSQL database named in `DATABASE_URL`
- To reset all data: `python manage.py flush` then `python manage.py seed_data`

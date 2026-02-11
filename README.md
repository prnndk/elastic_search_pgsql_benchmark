# ⚡ ES vs PostgreSQL — Performance Benchmark

Eksperimen komparatif performa **Elasticsearch** vs **PostgreSQL** untuk operasi Read & Write
pada use case **Product Catalog** (`name`, `description`).

---

## 📁 Struktur Project

```
pgsql-elasticsearch-compare/
├── docker-compose.yml            # 7 services (ES, Kibana, PG, pgAdmin, 2 backends, frontend)
├── README.md
├── backend-elasticsearch/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py                   # FastAPI + elasticsearch-py
├── backend-postgresql/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py                   # FastAPI + asyncpg
└── frontend/
    ├── nginx.conf                # Reverse proxy config
    └── index.html                # Dashboard UI
```

---

## 🚀 Cara Menjalankan

### Prasyarat
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (sudah terinstall & running)

### Langkah

```bash
# 1. Masuk ke folder project
cd pgsql-elasticsearch-compare

# 2. Build & jalankan semua services
docker-compose up --build -d

# 3. Tunggu semua services healthy (±30-60 detik)
docker-compose ps
```

### Akses

| Service              | URL                          | Keterangan                    |
|----------------------|------------------------------|-------------------------------|
| **Frontend**         | http://localhost:8080         | Dashboard benchmark           |
| **Backend ES API**   | http://localhost:8001/docs    | Swagger UI Elasticsearch      |
| **Backend PG API**   | http://localhost:8002/docs    | Swagger UI PostgreSQL         |
| **Kibana**           | http://localhost:5601         | Elasticsearch monitoring      |
| **pgAdmin**          | http://localhost:5050         | PostgreSQL admin panel        |

#### pgAdmin Login
- **Email:** `admin@admin.com`
- **Password:** `admin123`
- **Add Server:** host=`postgresql`, port=`5432`, user=`admin`, password=`admin123`, db=`benchmark`

---

## 🧪 Cara Menggunakan Dashboard

1. **Generate Data** — Masukkan jumlah produk, klik _Generate Products_
2. **Insert Data** — Klik _Insert into Both Engines_, lihat waktu per engine
3. **Search** — Ketik keyword, klik _Search Both_, bandingkan hasil & waktu
4. **Top 50** — Klik _Fetch Top 50_, lihat data & waktu response
5. **Benchmark** — Klik _Run Benchmark_, lihat perbandingan bar chart

---

## 📊 API Endpoints (per Backend)

| Method   | Path           | Deskripsi                                 |
|----------|----------------|-------------------------------------------|
| `POST`   | `/generate`    | Generate fake products (tidak insert)      |
| `POST`   | `/bulk-insert` | Bulk insert products, return waktu (ms)    |
| `GET`    | `/search?q=`   | Full-text search, return hasil + waktu     |
| `GET`    | `/top50`       | 50 data pertama + waktu                    |
| `GET`    | `/benchmark`   | Auto-generate 1000 + insert + search       |
| `DELETE` | `/clear`       | Hapus semua data                           |

---

## 🛑 Menghentikan Services

```bash
# Stop semua containers
docker-compose down

# Stop + hapus volumes (reset data)
docker-compose down -v
```

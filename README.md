# ViloxAPI

API OpenAI-compatible buatan sendiri dari Vilox. Gateway ringan tanpa
dependensi eksternal (Python standard library saja) yang meneruskan
`/v1/chat/completions` ke upstream, dengan API key sendiri di depan.

## Endpoint

- `GET /healthz` — status layanan
- `GET /v1/models` — daftar model (butuh `Authorization: Bearer <key>`)
- `POST /v1/chat/completions` — chat, streaming diteruskan apa adanya

## Konfigurasi (environment)

| Variabel | Arti |
|---|---|
| `VILOXAPI_KEY` | API key ViloxAPI untuk klien. Kosong = semua `/v1/*` ditolak (fail closed) |
| `VILOXAPI_UPSTREAM_URL` | Base URL upstream, mis. `https://.../v1` |
| `VILOXAPI_UPSTREAM_KEY` | Key upstream, tidak pernah dilog atau dikembalikan ke klien |
| `VILOXAPI_HOST` | Default `127.0.0.1` |
| `VILOXAPI_PORT` | Default `18710` |
| `VILOXAPI_MODEL` | Nama model yang diekspos, default `vilox-spark` |

## Jalan

```bash
VILOXAPI_KEY=... VILOXAPI_UPSTREAM_URL=... VILOXAPI_UPSTREAM_KEY=... \
  python3 -m app
```

## Tes

```bash
python3 -m pytest tests/ -q
```

Lisensi MIT.

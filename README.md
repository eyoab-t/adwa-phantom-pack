# Phantom Pack

**Adwa CTF · Reverse Engineering · Insane · Port 8093**

Nightfall's edge agent ships as a "phantom pack": a small stub that decrypts
its real checker into memory, flips the page executable, and only then asks for
the unlock phrase. The October build was repacked by ORACLE-7.

Recover the 20-character unlock phrase and submit it to the live service.

## Service

```text
GET  /download     stripped static x86-64 ELF
GET  /health       build/service JSON
POST /submit       answer=<phrase> -> flag on success
```

Example:

```bash
curl -O http://<host>:8093/download
curl -X POST http://<host>:8093/submit --data-urlencode 'answer=<phrase>'
```

The platform injects the real per-player flag at runtime; no flag is baked into
the artifact or the image.

## Run locally

```bash
docker compose up -d --build
curl -s http://127.0.0.1:8093/health
```

The local compose injects `AdwaCTF{local_test_flag_phantom_pack}` for testing.
The real event flag is injected by the platform.

## Hints

1. The `PHNT` header is cleartext: magic, 4-byte stage length, 4-byte seed.
   The stage that follows is encrypted.
2. The stub decrypts into anonymous memory and makes it executable. The real
   checker is a flat x86-64 blob, not an ELF section.
3. A tracer changes the keystream, so dumping under a debugger yields garbage.
   Unpack statically.

## Flag

Submit the printed `AdwaCTF{...}` value. The flag is dynamic per player.

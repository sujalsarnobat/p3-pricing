import os

REPLICA_ID = os.getenv("REPLICA_ID", "local")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://pricing:pricing@localhost:5432/pricing")
CLAIM_TTL_SECONDS = int(os.getenv("CLAIM_TTL_SECONDS", "900"))
SEARCH_MAX_NODES = int(os.getenv("SEARCH_MAX_NODES", "20000"))

PRICING_CACHE_ENTRIES = int(os.getenv("PRICING_CACHE_ENTRIES", "128"))

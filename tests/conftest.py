import os

# The suite sends more requests per minute than one client is allowed to.
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
# A developer's .env must never make the tests call a real provider.
os.environ["AI_ANALYSIS_ENABLED"] = "false"
os.environ["DATABASE_URL"] = ""

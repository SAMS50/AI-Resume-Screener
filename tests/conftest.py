import os

# The suite sends more requests per minute than one client is allowed to.
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"

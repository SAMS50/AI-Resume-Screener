MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_TEXT_LENGTH = 50_000
# Leaves room for two texts at their maximum length once they are URL-encoded.
MAX_REQUEST_BYTES = MAX_PDF_BYTES + 2 * 1024 * 1024

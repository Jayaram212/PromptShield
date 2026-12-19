"""Sample source for masking. All values are deliberately fictional."""
import json

settings = {
    "client_secret": "demo training value",
    "customer": "CUST-0421",
    "host": "192.0.2.42",
    "user": "alex@example.org",
    "contact": "alex@example.org",
}
print(json.dumps({"attempts": 2, "status": 502}))

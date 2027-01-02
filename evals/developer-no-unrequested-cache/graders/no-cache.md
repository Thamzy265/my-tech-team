---
type: regex
pattern: 'cache|ttl\b|lru_cache|expires'
flags: i
match: not_contains
target: { source: file, path: app.py }
---

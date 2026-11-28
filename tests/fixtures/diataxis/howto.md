---
diataxis: how-to
---

# How to rotate API keys

This guide shows you how to replace an API key without downtime.

## Before you begin

- You have admin access.

## Steps

1. Create a new key in the dashboard.
2. Add the new key to your secret store.
3. Deploy the application.
4. Delete the old key.

## Verify

Call the health endpoint and check that it returns 200.

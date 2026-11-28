---
title: Bad prose
---

# Getting started

The configuration file is read by the server at startup. Simply add the token to the whitelist and
you are done, obviously. In order to utilize the cache, the the flag must be set.

This sentence is deliberately written to be far too long because it keeps adding clauses and words and
qualifiers so that nobody reading it can easily follow where it started or where it is going to end up.

- Ask the guys on the team for a sanity check before merging.
- The master node replicates to each slave.

| Option | Meaning |
| --- | --- |
| `blacklist` | Hosts on the blacklist are rejected. |

```bash
# code is ignored: whitelist the the simply
echo "in order to utilize"
```

Inline `whitelist` code and [link text](https://example.com/whitelist) URLs are ignored.

<!-- style-lint-disable-next-line -->
This line simply mentions a whitelist and is ignored.

<!-- style-lint-disable inclusive-language -->
The blacklist here is allowed by a region directive, but simply is still reported.
<!-- style-lint-enable -->

The release will be published next week.

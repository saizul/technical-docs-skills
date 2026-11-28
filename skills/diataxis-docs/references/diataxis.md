# Diataxis reference

Diataxis (https://diataxis.fr/) by Daniele Procida sorts documentation by user need.

## The compass

| | Action (doing) | Cognition (knowing) |
| --- | --- | --- |
| **Study** (acquiring skill) | Tutorial | Explanation |
| **Work** (applying skill) | How-to guide | Reference |

Ask: is the reader doing something or trying to know something? Are they learning or working?

## Tutorial checklist

- [ ] Title promises an outcome: "Build your first X", "Getting started with Y"
- [ ] Opening says what the learner will build and be able to do afterwards
- [ ] "What you need" lists every prerequisite, with versions
- [ ] One path only: no "alternatively", no options to choose from
- [ ] Steps are numbered or `## Step N:` headings; each step ends with something visible
      ("You should see ...") the learner can compare with
- [ ] Every command was run and its output copied from the run
- [ ] Explanation limited to one sentence per step; link out for more
- [ ] Ends with "What you built" and "Next steps" (links to how-tos and explanation)

## How-to guide checklist

- [ ] Title is the goal: "How to rotate API keys" or "Rotate API keys"
- [ ] One or two lines on when to use it
- [ ] "Before you begin": access, versions, existing setup
- [ ] Numbered steps, one action each, with commands; branch only where real situations differ
- [ ] "Verify": how to prove it worked
- [ ] "Troubleshooting" for the errors people actually hit
- [ ] Links to the reference for every option used
- [ ] No teaching and no history

## Reference checklist

- [ ] Structure mirrors the product (one page per command, endpoint, config file, module)
- [ ] Same layout everywhere: synopsis, parameters/options table, return values, errors, example
- [ ] Every item has type, default, allowed values and description
- [ ] Neutral and complete; no advice, opinions or procedures
- [ ] Generated from code or spec where possible, so it stays accurate

## Explanation checklist

- [ ] Title is a topic: "About caching", "How authentication works", "Why event sourcing"
- [ ] Gives context, history, design reasons, trade-offs and alternatives
- [ ] Diagrams welcome; procedures are not (link to how-tos)
- [ ] Can be read away from the keyboard
- [ ] Links to the related tutorial, how-to guides and reference

## Folder layout

```text
docs/
  index.md               landing page: one line per section, who it is for
  tutorials/
  how-to/
  reference/
  explanation/           (or concepts/)
```

Navigation labels can be friendlier ("Get started", "Guides", "Reference", "Concepts"); the
split is what matters.

## What the script checks

| Type | Check | Severity |
| --- | --- | --- |
| all | title | error |
| tutorial | steps (3+) | error |
| tutorial | outcome, prerequisites, hands-on code, wrap-up, mixed-explanation | warning |
| tutorial | feedback ("You should see") | info |
| how-to | steps (2+) | error |
| how-to | prerequisites, verify, mixed-tutorial, mixed-explanation | warning |
| how-to | title-goal | info |
| reference | structure, mixed-how-to, mixed-explanation | warning |
| reference | neutral | info |
| explanation | mixed-how-to, headings | warning |
| explanation | code-heavy, links | info |
| all | type-mismatch (declared type scores much lower than another) | warning |
| none found | unclassified | warning |

A long paragraph is more than 120 words.

# Style rules

<!-- style-lint-disable -->
| Rule | Severity | Finds | Typical rewrite |
| --- | --- | --- | --- |
| repeated-word | error | "the the", "to to" | delete one |
| inclusive-language | warning | whitelist, blacklist, master, slave, sanity check, guys, dummy value, man-hours, manpower, grandfathered, cripple, crazy/insane, blind spot, he/she | allowlist, denylist, primary/replica, quick check, everyone, placeholder, person-hours, staff, legacy, slow down, surprising, gap, they |
| long-sentence | warning | more than `--max-words` (30) words in one sentence | split at "and", "which", "because"; use a list for sequences |
| passive-voice | suggestion | a form of "be" + past participle ("is read", "was written by") | name the actor: "The server reads ..." |
| filler-word | suggestion | simply, just, easily, obviously, clearly, of course, basically, actually, really, very, quite, easy, straightforward, please note that | delete, or describe the step instead of judging it |
| wordy-phrase | suggestion | utilize, leverage, facilitate, in order to, prior to, due to the fact that, functionality, e.g., i.e., etc., via, + config `terms` | use, help, to, before, because, feature, for example, that is |
| future-tense | suggestion, off by default | will/shall + verb | present tense: "The command creates ..." |
<!-- style-lint-enable -->

## What is skipped

Front matter, fenced code blocks, inline code, link destinations and reference labels
(link text is checked), bare URLs, HTML tags, template tags (`{{ }}`, `{% %}`), reference
definitions and table separator rows. Headings get only inclusive, repeated-word and
wordy checks; table rows only inclusive and repeated-word checks.

## Directives

```markdown
<!-- style-lint-disable-next-line -->
<!-- style-lint-disable -->            everything until enable
<!-- style-lint-disable passive-voice long-sentence -->
<!-- style-lint-enable -->
```

## Known false positives

- passive-voice: adjectives after "is" ending in -ed ("is outdated", "is enabled") are
  excluded by a list, but others slip through. Statements about state ("The port is closed")
  are fine.
- inclusive-language: literal identifiers (a `master` branch in someone else's repository,
  `--whitelist` flags of third-party tools). Use inline code for them.
- long-sentence: sentence splitting is heuristic around abbreviations and code.

## Why these rules

They follow common points of the Google developer documentation style guide and the
Microsoft Writing Style Guide. In short: active voice, second person, present tense, short sentences,
plain words, and inclusive, bias-free terms. Readers who use translation tools or read in a
second language benefit most.

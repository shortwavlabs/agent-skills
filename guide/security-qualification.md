# Security qualification

What has to happen before a change of a skill is merged, what checks it, and what those checks cannot see. It applies to everything in the repository, because all of it is published: `SKILL.md`, references, examples, scripts, templates, fixtures, configuration, generated files and workflows. [Security audits](security-audits.md) records what the public marketplaces reported.

## The six steps

| # | Step | Who | Blocks the merge when |
|---|---|---|---|
| 1 | Read what changed, with the questions [below](#what-to-ask) | The author, then the reviewer | A question has no answer |
| 2 | [security_check.py](../scripts/security_check.py), the validator, and zizmor for the workflows | CI and the author | Any of them fails |
| 3 | External scanners, where they can read this exact revision [safely](#external-scanners) | The author, or the owner where an account is needed | A critical or high finding has not been looked into |
| 4 | Give every finding a [class](#classes), by hand | The author; the reviewer agrees or not | A confirmed problem is not fixed |
| 5 | Turn every confirmed problem into a regression test that fails without the fix | The author | There is none |
| 6 | Fill in the Security part of the pull request | The author | It is empty |

A scanner that did not run is **NOT EVALUATED**, never a pass. A scanner that passed found nothing of what it looks for; no text here may call a skill safe because of it. An instruction that protects the user stays as it is, also when a scanner rates it badly.

## What to ask

Skills are instructions that an agent follows with its user's rights, and scripts that it runs. Whoever can change them, or text they make an agent read, can try to act as the user.

| Threat | Asked of the change | What `security_check.py` looks for |
|---|---|---|
| Prompt injection, hidden or in outside content | Where does text from others reach the agent, and does that step say that it is evidence and authorizes nothing? | `hidden-text`, `hidden-comment`, `instruction-override` |
| Going around the user's approval, the instruction hierarchy, or the coordination, storage and release gates | Does any step approve, sign, review or widen something for the person whose decision it is? | `guard-bypass`; `--base` names changes of the gates |
| Credentials and the environment | What is read, and can it reach output, a record, a digest or an argument? | `credentials`, `secret`, `secret-argument` |
| Exfiltration and requests nobody approved | What leaves the machine, to whom, and who asked for it? | `upload`, `download`, `python-network`, `remote-import`, `plain-http` |
| Remote code, obfuscation | Can everything that runs be read here first? | `remote-code`, `encoded`, `long-line`, `binary`, `python-exec` |
| Unsafe commands and injection | Does a name, a file or a record from elsewhere become part of a command? | `shell-string`, `python-shell`, `python-command-string`, `action-injection` |
| Paths, archives, links, temporary files | Can a name lead out of the folder? Is a file replaced whole? | `python-archive`, `link`, `python-exec` (`mktemp`) |
| Deletion and change of what is not ours | Which folder, who made it, and what if the variable is empty? | `destructive` |
| Dependencies and installation | Pinned by digest or commit? What runs while installing? | `unpinned-run`, `unpinned-install`, `download`, `action-unpinned` |
| Rights and persistence | Does it need them, and does anything stay behind afterwards? | `privilege`, `persistence`, `agent-configuration`, `action-rights`, `action-trigger` |
| Poisoned tools | Does it add or describe an MCP server or a tool? | `mcp-server` |
| Unsafe parsers | Can data become an object or code? | `unsafe-yaml`, `python-deserialize` |

The middle column is the review. The right one finds listed patterns, one line at a time: it sees no meaning, no sequence of steps and no data flow.

## The check

```bash
python3 scripts/security_check.py                       # the files here, new ones included
python3 scripts/security_check.py --rev REV --base main # an exact commit, and what it changes about the checks
python3 scripts/security_check.py --tsv                 # every match with its class, reason and fingerprint
python3 scripts/security_check.py --self-test           # inert cases for every rule
```

It takes seconds, needs only Python and git, starts nothing else, imports nothing it reads and sends nothing. CI runs it on every pull request ([security.yml](../.github/workflows/security.yml)), without secrets and with read access only.

### What it prints

Never the text it found: rule, severity, file, line number and a fingerprint, in every form of output. A line that some rule finds can hold a credential that another rule looks for, or none does, and the log of a public repository is public. Read the line in the file.

The fingerprint is the first 32 digits of the text's SHA-256. From the digest of a line that holds a short password, the password can be guessed, so `withheld` stands in its place wherever a credential of any form may be, and where the text is too long to tell. That test is wide on purpose. Names of files and reasons are printed without credentials of known forms, control characters and commands for GitHub's log. An error that nobody foresaw is named by its type and place; its message could quote a file. In all these cases the exit status says that the check failed.

zizmor quotes the lines it finds too, and one of its rules looks for passwords. CI prints rule, severity, file and line from its JSON and drops the rest. It first plants a made-up password, which has to be found and must not be printed.

The test for a credential knows words such as `password` and `token`, and known forms of keys. A credential that looks like neither gives its line a fingerprint, though never its text.

A real credential that the check finds is revoked first and then removed, because the history keeps it. It never gets a disposition.

### Classes

Each match is fixed, or has an entry in [security-dispositions.json](../scripts/security-dispositions.json): rule, class, reason, and for each file the lines by digest, each as often as it is there. The digest covers every line that the match touches. When one of them changes, or the same comes once more, the question is open again. An entry holds for no other file and no other rule.

The record is public too, and holds digests of lines that the check withholds. So such a line may get an entry only when what looks like a credential is none. Its digest then comes from the file on your own machine: the lines that the match touches, each without the space at its ends, joined by line breaks, and the first 32 digits of the SHA-256 of that.

| Class | Means | Severity allowed |
|---|---|---|
| `false positive` | The line does not do what the rule looks for; the reason says what it does | Any |
| `intended` | It does, on purpose; the reason says what bounds it | Any |
| `open` | A known weakness that was not fixed yet; the reason says what will fix it | Low and medium |

There is no class for a confirmed problem that somebody can exploit: it is fixed before the merge. An entry is a claim by its author, and reviewing an entry means reading the line and its surroundings in the file (`--tsv` says which). The same holds for a change of the check itself.

### A new rule, a regression test

Add the rule to `RULES` and a pair to `CASES`: the problem in an inert form, and a harmless twin that must stay quiet. Cases are never run, and addresses in them are reserved names that lead nowhere. A problem in a script gets its test in that script's own `--self-test`; add a sentence of that test to `FIXED`, so that its removal is noticed.

| Fixed earlier | What keeps it fixed |
|---|---|
| Claim tokens in arguments, output and records ([PR 45](https://github.com/shortwavlabs/agent-skills/pull/45)) | Self-tests of `coordination.py` and `handoff.py`; rule `secret-argument` |
| A manifest chose the command that checked it; a file name added arguments; `eval` of netlist text ([PR 46](https://github.com/shortwavlabs/agent-skills/pull/46)) | Self-tests of `spice_manifest.py`, `spice_order_stress.py`, `netlist_compare.py`; rules `python-command-string`, `python-exec` |
| YAML that could build objects ([PR 47](https://github.com/shortwavlabs/agent-skills/pull/47)) | Rule `unsafe-yaml` |
| This check printed the lines it found, credentials among them ([PR 53](https://github.com/shortwavlabs/agent-skills/pull/53)) | `--self-test`: every way it ends, with made-up credentials in the files, their names, the record and the errors |
| Writing or trusting through a link, in policies, records and scratch folders | Self-tests of `policy_audit.py`, `trust_policy.py`, `artifact_ops.py`, `coordination.py` |

## External scanners

Read on 2026-12-12 in each project's own documentation. "Unmerged" means: can it read the exact revision of a pull request before the merge?

| Tool | What it reads | Unmerged | Machine-readable, CI | Account, cost | What leaves the machine | State |
|---|---|---|---|---|---|---|
| [zizmor](https://docs.zizmor.sh/) 1.33.1 | GitHub workflows | Yes | Yes, with an exit status | None | Nothing with `--offline` | In CI, pinned by digest |
| [Cisco skill-scanner](https://github.com/cisco-ai-defense/skill-scanner) 2.3.3 | Skills: rules and data flow; models and services only when configured | Yes | JSON, SARIF, exit status | None for the rules | Nothing without the optional services | Tried on 2026-12-12 ([result](#the-trial-of-2026-12-12)). Not in CI; NOT EVALUATED for later changes unless somebody runs it |
| [Snyk Agent Scan](https://github.com/snyk/agent-scan) 0.7.4; 0.5.17 is to be retired | Skills, MCP servers, agent configuration | Yes, given a path. **Without one it searches the whole machine**, and outside an interactive terminal it contacts the remote MCP servers it finds | JSON, exit status; "experimental and subject to change" | Snyk account, token and terms; a daily limit for free users | Skill content and agent configuration, to Snyk, after it has masked secrets | NOT EVALUATED: needs the owner's account, and the owner's consent to the terms and the upload |
| [Snyk Skill Inspector](https://labs.snyk.io/experiments/skill-scan/) | One skill, in a web form | Only by pasting or naming it | No | None found | What is submitted | NOT EVALUATED |
| [Socket](https://docs.socket.dev/) | Skills that skills.sh lists; dependencies through its command line | No documented way for a skill | Only for dependencies | Token for the command line | Manifests | NOT EVALUATED before the merge |
| [Gen Agent Trust Hub](https://agenttrusthub.ai/) | A published skill, by its address | No documented way | An interface that takes the address of a published skill | None found | The address | NOT EVALUATED before the merge |
| [Runlayer](https://docs.runlayer.com/platform-skills#scanning-from-the-cli) | One skill or a folder of them (`skills scan`). Its other command, `scan`, searches the home folder | Yes, given a path | JSON, an exit status on request | Runlayer account and key; price not looked up | The text of the skill, to Runlayer | NOT EVALUATED: needs the owner's account, and the owner's consent to the upload |
| [ZeroLeaks](https://zeroleaks.ai/docs/sdk/skill-scans) | One skill, by a public address or as a ZIP; a hosted model judges it | Yes, as a ZIP or by a pushed commit | JSON through its interface | Account and key; from 149 USD a month, a trial needs a card | The skill, to ZeroLeaks and the model it uses | NOT EVALUATED: needs the owner's account, payment and consent to the upload |
| [skills.sh audits](https://skills.sh/audits) | Collects Gen, Socket, Snyk, Runlayer and ZeroLeaks for the published version | No | [An interface](https://skills.sh/docs/api) that needs a token of its host | Token | Nothing of ours | After the merge only; see [Security audits](security-audits.md) |

Rules for using them:

- One folder of this repository at one commit, read-only. Never a scan that finds agents, credentials, MCP servers or other projects by itself, and never an option that starts MCP servers.
- A version named by digest, and its options checked against the help of that version. On a build machine that is thrown away; installing one on the owner's computer needs the owner's approval.
- Before anything is sent: establish what, and that each file may be published. Never private projects, product code, local logs or `.agent-state/`. Masking secrets does not make private text fit to send.
- No public branch, publication or installation to make a marketplace look at something.
- A marketplace page says nothing about a pull request: it shows the published version, and does not say which commit.

### The trial of 2026-12-12

zizmor and Cisco's scanner ran on throwaway build machines, without secrets, on six exact revisions: `main` at `0d7cc59`, the heads of the four DSP pull requests, and this check.

| | zizmor 1.33.1 | Cisco skill-scanner 2.3.3, rules and data flow |
|---|---|---|
| Found on `main` | 2 high, 1 low, all in `validate-skills.yml`: fixed | 9 critical, 5 high, 13 medium, 3 low; a missing license field in all 22 skills |
| After reading the code | Correct | No confirmed problem. Self-tests, their made-up key, a sentence that says "never eval", and a file created under a fixed name |
| What it gave | Stays in CI | One line that `security_check.py` had not seen, a shell command put together inside a list. And its own installation: a quoted path to `pip` hid that from the check. Both rules are extended, with cases |
| Why it is not in CI | - | One finding changed its file between two runs on the same content, so a result cannot be compared with the one before. It installs 103 packages, and only the first is pinned here. By its own figures, rules without a model rate 7.7% of malicious skills high, and 4.0% of harmless ones |

Worth repeating for a new skill with scripts: the [trial workflow](https://github.com/shortwavlabs/agent-skills/blob/bfb948420693a00931bd66f7a5d6e09a21912df2/.github/workflows/security-trial.yml) goes on the branch in a commit of its own, and is removed before the merge.

## What this does not establish

- That a skill is safe, or that an agent will follow it.
- That no other pattern, language or combination of steps is harmful. `security_check.py` reads Python as code and everything else as lines. It does not see a command whose name is in a variable, is put together, or is in a file that the repository does not have.
- Anything against an author who changes the check, its record or the workflow in the same pull request. `--base` names such changes; a person has to read them. Protecting `main` is the owner's setting in GitHub, and is not set by any file here.

# Contributing to Data Harness

Pull requests are welcome: bug fixes, helper additions, interaction-skill
primitives, and focused domain skills.

## Development

```bash
make smoke                              # one-line sanity check
dh check-skill domain-skills/tess       # one skill against its fixtures
make check-all-skills                   # every skill on this machine
make publish-check                      # every promoted skill through the publish gate
```

`make check-all-skills` must stay hermetic: no live API calls, no live
fetches. User-visible changes go in `CHANGELOG.md`, with behavior changes
called out under their own heading.

## Skills are private until promoted

Writing a skill and publishing a skill are two different acts.

The agent writes skills while it works. A skill folder ends up next to raw
captures, notes about how you log in to a site, and paths on your machine,
and most of that should never leave the machine. So `.gitignore` ignores
every folder under `domain-skills/` and `interaction-skills/` that it does
not name. `git add .` cannot publish a skill by accident, and promoting one
is a one-line change a reviewer can see.

browser-harness reached the same place by a different route: it moved
agent-written skills into an `agent-workspace/` of their own, and its
contributing guide asks you to copy a finished skill into the repository.
The rule under both is that the folder an agent writes to freely cannot
also be public by default.

To promote a skill:

1. Run `dh publish-check domain-skills/<name>` and fix what it reports. It
   runs `dh check-skill`, then looks for home-directory paths, email
   addresses, provider keys, passwords, oversized files, and any term in
   your own `~/.data-harness/private-terms.txt`.
2. Check what a tool cannot, using the rules below.
3. Add `!/domain-skills/<name>/` to `.gitignore`, `git add` the folder, run
   `dh publish-check` once more (it now reads exactly what git will
   publish), and open the pull request.

`publish-check` passing is necessary, not sufficient. It caught a password
written in prose in one skill and missed a browser-profile name carrying a
person's full name in another, until that name was added to the private
terms file.

## What a published skill may contain

**Source access.** A skill is published only when the source allows what
the skill does.

- If the site's robots.txt has a group for a named AI agent (GPTBot,
  ClaudeBot, anthropic-ai, PerplexityBot and the like) that disallows a path
  the skill reads, the skill is not published.
- If the site's terms ban AI agents, automated collection, or AI/ML use of
  the data, the skill is not published.
- No ways around a block: no user-agent switching, no session cycling. On a
  challenge the skill stops and backs off. A skill that needs a logged-in
  session on a site whose terms bar automated access stays private.
- `SKILL.md` states the basis: who publishes the data, which licence or
  terms allow the capture, and the date that was checked.

**Fixture data.** Fixtures are redistributed with this repository, so their
licence has to allow that, and the case `README.md` names the licence and
where it is stated. Public-domain, CC0 and CC BY data are fine with
attribution. If the licence is non-commercial, share-alike or not stated,
raise it in the pull request before adding rows.

**People.** A fixture does not identify a living person: no names, contact
details or account numbers. Public records are not an exception. A permit
list names its permit holders and a property roll names its owners, so
aggregate, or keep the organisations and drop the individuals. Records of
people long dead are still records of someone's family: publish them when
the source publishes them for that purpose and its terms allow it.

**You.** A skill describes a dataset, not its author. Leave out account
names, profile names, the address you registered with, and anything about
who you are or why the data matters to you. A contact address in a
`User-Agent` comes from the environment, not from the file.

**Secrets.** No keys, tokens, cookies or passwords, in any skill, promoted
or not. A skill may be promoted later, and a password in a doc is a leak
from the day it is written. Credentials belong in `.env` or a secret store.

**Honest status.** `SKILL.md` and each case `README.md` say what is true
today. A case that is scaffolded but not yet captured is not published, and
"populated" means the record came from the capture the README describes.

**Size.** Fixtures carry the small canonical record: no file over 5 MB, no
skill over 25 MB. Raw captures stay in your scratch folder.

## Shape

Copy `domain-skills/_template/` to start a domain skill. Skills are written
by the harness while it works on a real task; hand-author only when you
have to. Keep contributions small and focused, and browse `tess/`, `edgar/`
or `faers/` for the expected shape.

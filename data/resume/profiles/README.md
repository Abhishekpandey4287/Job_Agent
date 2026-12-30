# Resume profiles

Each subdirectory is one role track. Discovery, Resume, and Referral agents all
respect the same `.env` profile flags and priority order.

## Folder layout

Add one folder per role. The only file you need to supply is `master.tex`.

```
profiles/
  1-AI/
    master.tex
    master_resume.json
    profile.json
  2-Android/
    master.tex
  3-Backend/
    master.tex
```

The next profile load creates both missing JSON files without overwriting
existing edits. Use the existing resume templates for the best extraction of
experience, projects and skills. Review the generated JSON if your LaTeX uses
custom macros. To refresh a changed resume, move the old `master_resume.json`
outside the folder before the next load.

The number in a folder name takes precedence over saved metadata. Lower numbers
come first for qualifying jobs. A job matching multiple profiles uses its highest
scoring resume, with priority breaking ties. Unnumbered folders default to 999.
Suffixes such as `Java-2` also work.

## profile.json example

```json
{
  "id": "flutter",
  "label": "Flutter",
  "priority": 3,
  "aliases": ["FLUTTER", "Dart", "Cross-Platform"],
  "title_hints": ["flutter", "dart", "cross-platform mobile"]
}
```

Numbered prefixes (`1-`, `2-`, `3-`) control execution and Excel ranking priority
(lower number = higher priority).

## Turn profile-based agent mode on or off

In `.env`:

```
PROFILE_BASED_AGENT=true
PROFILE_AI=true
PROFILE_ANDROID=true
PROFILE_BACKEND=false
```

| Setting | Behavior |
|---|---|
| `PROFILE_BASED_AGENT=true` | All three agents (discovery, resume, referral) process **only** profiles with `PROFILE_<ID>=true` |
| `PROFILE_BASED_AGENT=false` | All three agents process **every** folder under `profiles/`; individual `PROFILE_*` flags are ignored |
| `PROFILE_<ID>=false` | Skips that track when master is `true` (id = folder name without priority number) |

Missing or invalid flags stay off in selective mode. For a folder named
`3-Data-Analyst`, use `PROFILE_DATA_ANALYST=true`. The older `ACTIVE_PROFILES`
list no longer limits either mode.

`PROFILE_BASED_SEARCH` is still accepted as a deprecated alias for
`PROFILE_BASED_AGENT`.

LLM failover for personalization: Gemini → Groq → Cerebras (see `.env`).

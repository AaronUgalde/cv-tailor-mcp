# `cv_facts.yaml` schema

This is the contract between your data (`cv_facts.yaml`), the `get_facts`/`render_cv`
tools, and the LaTeX template. See [`cv_facts.example.yaml`](../cv_tailor_mcp/examples/cv_facts.example.yaml)
for a complete, working (fictional) example.

`schema_version: 1` is the only version today. If this schema ever changes in
a breaking way, the version number will bump and this doc will say so.

## Top-level keys

```yaml
schema_version: 1
person: {...}          # required, one object
education: [...]       # list of education entries
experience: [...]      # list of experience entries
projects: [...]        # list of project entries
skill_groups: [...]    # list of skill-group entries
```

## `person` (required fields)

| Field | Example |
|---|---|
| `name` | `"Jane Doe"` |
| `location` | `"Austin, TX"` |
| `email` | `"jane.doe@example.com"` |
| `phone` | `"+1 512 555 0100"` |
| `linkedin_url` | full URL |
| `linkedin_label` | display text, e.g. `"LinkedIn: /in/janedoe"` |
| `github_url` | full URL |
| `github_label` | display text, e.g. `"GitHub: janedoe"` |

## `education[]`

`id`, `institution`, `location`, `degree`, `graduation`, `gpa`, `coursework` (list of strings),
`tags` (list of strings, your own vocabulary).

## `experience[]`

`id`, `company`, `location`, `title`, `dates`, `tags`, and `bullets: []` where each
bullet is `{id, text, tags}`. `text` is inserted into the template **as-is** --
write it as final LaTeX (`\textbf{...}`, escaped `\%`/`\&`/`\_`/`\#`, etc.), not
plain prose, so `render_cv` never has to guess at formatting.

## `projects[]`

`id`, `title`, `github`, `subtitle`, `stack` (a `·`-separated string, e.g.
`"Python · FastAPI · PostgreSQL"`), `tags`, and `bullets: []` (same shape as
experience bullets).

## `skill_groups[]`

`id`, `label`, `skills` (list of strings), `tags`.

> Note: this field is called `skills`, not `items` -- Jinja2 resolves
> `dict.attr` via `getattr` before falling back to `dict['attr']`, so a field
> literally named `items` would silently resolve to Python's built-in
> `dict.items` method instead of your list. Same gotcha applies to `keys`/`values`
> if you ever extend the schema -- avoid those names for data fields.

## Tags

Tags are **entirely free-form** -- there is no fixed taxonomy. Pick words that
describe the job families you apply to (e.g. `backend`, `ml`, `llm`, `cloud`,
`frontend`, `data`, `quant`, `ops`). Both entries and individual bullets can
carry tags; `get_facts(tags=[...])` matches if *either* the entry or any of
its bullets has a matching tag, so a broadly-relevant experience entry can
still surface a narrowly-relevant bullet.

## Typed render request

```yaml
variant: "acme"                 # slug -> writes cv_acme.tex in CV_OUTPUT_DIR
tagline: "Backend Engineer Intern Candidate · Cloud & Data" # plain text
summary: "2-4 sentence plain prose; LaTeX characters are escaped."
education:
  - id: edu_utaustin
    header_override:             # temporary; cv_facts.yaml is unchanged
      graduation: "Expected Graduation: December 2027"
skill_group_ids: ["languages", "backend_cloud"]
experience:
  - id: acme_backend_intern
    bullet_ids: [acme_api_bullet, acme_pipeline_bullet]
    bullet_overrides:
      acme_api_bullet: "Tailored plain text with 25% improvement."
    extra_bullets:
      - latex: "Explicit raw \\textbf{LaTeX} opt-in."
    header_override:
      title: "Backend Engineering Intern"
projects:
  - id: proj_taskflow
    bullet_ids: [taskflow_realtime_bullet]
    header_override:
      subtitle: "Distributed Systems Project"
spacing_profile: "auto"          # auto | default | compact | tight
```

Every id is validated against `cv_facts.yaml`, unknown fields are rejected,
and a bullet override must reference a selected bullet. Temporary header
overrides support:

- education: `institution`, `location`, `degree`, `graduation`, `gpa`,
  `coursework`;
- experience: `company`, `location`, `title`, `dates`;
- projects: `title`, `github`, `subtitle`, `stack`.

Plain request strings are escaped for LaTeX automatically. Existing YAML
strings remain trusted LaTeX. Use `{"latex": "..."}` only when a new value
intentionally contains balanced raw LaTeX commands.

### `spacing_profile`

`render_and_compile` defaults to `auto` and tries:

1. `default` -- normal spacing (Aarón's original hand-tuned values)
2. `compact` -- tighter `\vspace`, `\linespread{0.97}`, narrower itemize margins
3. `tight` -- tightest preset before things start looking visibly cramped

The result includes `.tex` and PDF paths, page count, selected profile, and
structured diagnostics. Validation detects unresolved template syntax,
malformed LaTeX artifacts, control characters, placeholders, missing
sections, multiple pages, and abnormal PDF whitespace. If `tight` still
overflows, trim content rather than compressing it further.

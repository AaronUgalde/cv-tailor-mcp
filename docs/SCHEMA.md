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

## `render_cv` payload contract

```yaml
variant: "acme"                 # slug -> writes cv_acme.tex in CV_OUTPUT_DIR
tagline: "Backend Engineer Intern Candidate · Cloud & Data"
summary: "2-4 sentence LaTeX-ready prose."
education_ids: ["edu_utaustin"] # optional, defaults to ALL education entries
skill_group_ids: ["languages", "backend_cloud"]
experience:
  - id: acme_backend_intern
    bullet_ids: [acme_api_bullet, acme_pipeline_bullet]
    bullet_overrides:
      acme_api_bullet: "Tailored LaTeX-ready wording for this CV only."
    extra_bullets: ["Optional short custom bullet, written fresh, LaTeX-ready."]
projects:
  - id: proj_taskflow
    bullet_ids: [taskflow_realtime_bullet]
spacing_profile: "default"       # "default" | "compact" | "tight"
```

Every `*_id`/`*_ids` value is validated against `cv_facts.yaml` before anything
is written. An unknown id returns an error -- `render_cv` will never invent a
bullet that isn't in your facts file.

`bullet_overrides` maps selected bullet ids to replacement LaTeX-ready text.
The replacement is used only in the generated CV; `cv_facts.yaml` is never
modified. An override must reference an id in the same entry's `bullet_ids`.
Use `extra_bullets` for a new one-off bullet that has no source id.

### `spacing_profile`

There's no auto-fit-to-one-page tool in v1. If `compile_cv` reports more than
1 page, call `render_cv` again with the next-tighter profile:

1. `default` -- normal spacing (Aarón's original hand-tuned values)
2. `compact` -- tighter `\vspace`, `\linespread{0.97}`, narrower itemize margins
3. `tight` -- tightest preset before things start looking visibly cramped

If `tight` still overflows, the actual fix is trimming content (fewer bullets,
shorter wording), not spacing.

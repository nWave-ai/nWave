# document

`document` renders briefs and HTML pages from canonical handoffs. Uses the [common write options](index.md#common-write-options).

| Option | Meaning |
|---|---|
| `--product` | Render project product documents; omitted renders the selected feature or epic |
| `--handoff` | Repeatable feature handoff input for project aggregation; omission adds none |
| `--overview` | Project scope only: write `docs/product/overview.md` and `overview.html` (vision, backlog and the decision list) instead of the project brief; implies `--product`; refuses `--feature` and `--handoff` |

Feature and epic mode use their configured handoff. Project aggregation replaces supplied feature sections and preserves other feature sections. Returns written or unchanged paths.

`--product` alone writes the project brief and never the overview; `--overview`, with or without `--product`, writes only the two overview files and never the brief, so the two options write different documents into the same `docs/product` directory. A write that fails on the overview page leaves `overview.md` already new while the refusal names only the page; a rerun after the block is removed brings both files to their current bytes. A process killed between the two writes is not covered by a test.

## Readable brief check

If the readable brief is on, `document` checks each markdown brief that it writes. The check covers the feature brief, the product brief from `--product`, and the overview from `--overview`. It also applies if `documents.html` is false.

The charter close and the design close run the same check on the briefs they write. Their refusal has the same form.

A Mermaid diagram refuses the command if its block has no `%% alt:` line, has more than one, has an empty one, or has more than 25 distinct nodes. The WHAT line names the brief file, the diagram number and its rule. The WHY and HOW lines give the fix. The command writes no file.

If the readable brief is off, no diagram is checked.

Refusals: MissingFact, PartInvalid, ConfigurationMalformed, HandoffInvalid, FeatureUnknown, DestinationInvalid. See the verified rendering command in the [tutorial](../../tutorial-nwdes-first-feature/).

## Write and read a produced document

`document write` stores a document a role produced, and `document read` prints it back. The role names the kind and the file name; it never names a path.

| Option | Meaning |
|---|---|
| `--kind` | The document kind: one of the kinds the location table declares. An unknown kind is refused, naming the kinds it places |
| `--name` | The file name inside the kind's folder: one name with no folder part |
| `--feature` or `--epic` | Required for the feature or epic kind and refused for every other kind; the document lands under that feature's or epic's folder |
| `--body-file` | `write` only: the file whose bytes are the document, stored as bytes; omitted, the bytes are read from standard input |

`write` prints `WROTE` and the place it wrote, or `UNCHANGED` and the place when the stored bytes already equal the body; the same bytes never rewrite the file. `read` prints the stored bytes and nothing else, so a body that is not text comes back unchanged. An empty body is refused as missing.

### Where a document lands

The folder of a kind is decided by the first of these that is set, in this order:

1. The kind's own full-path key, when it has one: `nwdes.project.directory` for `product`, `nwdes.feature.directory` for `feature`, `nwdes.epic.directory` for `epic`, `adr.directory` for `adr`. These keys have existed since before the verbs and are unchanged.
2. The kind's folder key `documents.<kind>.directory`, declared for each of the other fourteen kinds. It replaces the folder of that kind alone.
3. The documents root `documents.root` (default `docs`) joined with the kind's folder from the location table, for example `docs/research`.

Feature and epic documents are placed under their own folder, the feature's or epic's identity below the kind's folder. The repository tier wins over the global tier for every key; a feature or epic tier may not set the documents root. A folder key that leaves the repository is refused, naming the key.

A folder key can point a kind into a folder nwdes manages. The protection below applies to the place the document resolves to, so it holds for any override.

### Names nwdes refuses

The names nwdes writes itself are refused in a managed folder and anywhere below it, at any depth: the product folder (the ADR folder lies inside it, so ADR files are covered too) and the folder of each feature or epic. The owned names are `handoff.json`, `brief.md`, `architecture.md`, `acceptance.md`, their `.html` pages, `overview.md`, `overview.html`, and the `runs` and `.nwdes-drafts` folders, so a file inside a run-record folder is refused as well. The check is on the place a document resolves to, so an override that points a kind into or below a managed folder is refused too. Folders are compared by path component: a sibling such as `feature-notes` beside `feature` is not below it. An ADR file name is refused in the ADR folder, because the register changes only through the adr verbs. A name with a folder part, a parent or current folder, or no characters is refused.

Refusals: MissingFact, PartInvalid, ConfigurationMalformed, InputUnreadable. Each names what failed, why, and how to fix it. A refused invocation writes no file and prints no place.

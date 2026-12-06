# Mermaid Diagramming Guide

Use Mermaid for version-controlled, diffable diagrams embedded directly in RFCs, READMEs, ADRs, GitHub/GitLab Markdown, and Obsidian.

**Platform compatibility:**
- **Native support:** GitHub/GitLab Markdown, Obsidian, Antigravity artifacts.
- **Confluence:** Requires an installed Mermaid macro/app; if unavailable, warn the user and prefer `drawio-skill` or exported PNG/SVG.
- **Google Docs:** Does **not** render Mermaid natively; warn the user and offer an exported image, table, or concise ASCII flow instead.

---

## 1. Choose the Right Diagram Type

| What You Are Explaining | Mermaid Type | Notes |
| :--- | :--- | :--- |
| System architecture, pipelines, decision trees | `flowchart LR` / `flowchart TD` | Prefer `flowchart` + `subgraph` over experimental `C4*` for reliable rendering across GitHub, Obsidian, Confluence, and Antigravity |
| API / RPC request flows, auth, async callbacks | `sequenceDiagram` | Best for time-ordered calls, retries, and `alt`/`opt` error branches |
| Database tables and foreign-key relationships | `erDiagram` | Shows cardinality (`1:N`, `M:N`) and key columns |
| Job/order/connection lifecycles | `stateDiagram-v2` | Shows valid states, events, and terminal transitions |
| Domain models, interfaces, OOP hierarchies | `classDiagram` | Best for module contracts and inheritance/composition |

---

## 2. Layout & Readability Rules

- **One abstraction level per diagram:** Keep to **<= 12-15 nodes**. For larger systems, draw one high-level Overview and separate Detail diagrams per subsystem.
- **Pick direction intentionally:**
  - `flowchart LR`: data pipelines, request paths, CI/CD, event streams.
  - `flowchart TD`: layered architectures, org/service hierarchies, decision trees.
- **Group boundaries:** Wrap services, VPCs, or trust zones in `subgraph zone_id["Display Label"]` with explicit IDs.
- **Label every meaningful edge:** Put verbs or protocols on arrows (`gRPC`, `writes`, `on timeout`), not bare unlabeled lines.
- **Ground in code/specs:** Every service, queue, table, and status transition must match actual code or agreed design—never invent components for symmetry.

---

## 3. Syntax Guardrails (Prevent Broken Renders)

1. **Quote labels with special characters:** Any label containing `( ) [ ] { } : / "` or punctuation must be double-quoted: `gw["API Gateway (Kong)"]`.
2. **Avoid reserved keywords as bare IDs:** Never name a node `end`, `subgraph`, `graph`, `style`, `class`, or `default` in lowercase—use `EndNode`, `DoneState`, etc.
3. **Avoid raw HTML tags:** Skip `<br>`, `<b>`, or `<i>` inside labels so strict Markdown renderers do not reject or escape them.
4. **`sequenceDiagram` discipline:** Declare `participant` / `actor` aliases at the top, pair every `alt` / `opt` / `loop` / `par` with `end`, and distinguish sync calls (`->>`) from responses (`-->>`).
5. **`erDiagram` discipline:** Use `UPPER_SNAKE_CASE` entity names (no spaces) and valid cardinality connectors (`||--o{`, `||--|{`, `}o--o{`).
6. **`stateDiagram-v2` discipline:** Declare multi-word state names using aliases (`state "In Progress" as InProgress`) and quote or avoid colons in transition labels.
7. **Theme-safe styling:** Omit custom colors by default so light and dark themes both stay legible. If using `classDef`, specify `fill`, `stroke`, and `color` together.

---

## 4. Safe Reference Templates

### Architecture / Flow (`flowchart LR` with `subgraph`)
```mermaid
flowchart LR
    Client["Web Client"] -->|HTTPS| GW["API Gateway"]
    subgraph core["Order Service"]
        API["REST Handler"] --> Queue["Outbox Worker"]
    end
    GW --> API
    API -->|reads/writes| DB[("Postgres (orders)")]
    Queue -->|publishes| Broker["Kafka Topic"]
```

### API / Error Flow (`sequenceDiagram`)
```mermaid
sequenceDiagram
    participant C as Client
    participant S as Auth Service
    participant DB as User Store

    C->>S: POST /v1/token
    S->>DB: Lookup user
    DB-->>S: User record
    alt Valid credentials
        S-->>C: 200 OK (JWT)
    else Invalid credentials
        S-->>C: 401 Unauthorized
    end
```

### Database Schema (`erDiagram`)
```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    CUSTOMER {
        uuid id PK
        string email UK
    }
    ORDER {
        uuid id PK
        uuid customer_id FK
        string status
    }
```

### Lifecycle (`stateDiagram-v2`)
```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid: payment_confirmed
    Pending --> Cancelled: timeout
    Paid --> Refunded: refund_issued
    Cancelled --> [*]
    Refunded --> [*]
```

---

## 5. Pre-Output Check

Before finalizing any Mermaid block, verify:
- Balanced quotes (`"`) and node delimiters (`[]`, `()`, `{}`).
- Every `subgraph`, `alt`, `opt`, `loop`, and `par` block has a matching `end`.
- No bare reserved keywords (`end`, `default`, `class`) used as node IDs.

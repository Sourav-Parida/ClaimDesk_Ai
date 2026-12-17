# Claims Assessment Assistant — Architecture

This diagram reflects the current implementation: a Streamlit interface, FastAPI service, deterministic claim calculations, a LangGraph specialist workflow, access-controlled retrieval, and human review. It distinguishes runtime request paths from the offline document-ingestion path.

```mermaid
flowchart LR
  %% User-facing request and identity boundary
  subgraph Users[People and identity boundary]
    Officer[Claims Officer]
    Reviewer[Claims Reviewer]
    Gateway[Trusted authentication gateway\n(injects role and user identity)]
  end

  subgraph UI[Presentation layer · Streamlit]
    OfficerUI[Officer workspace\nclaim lookup · assessment · submit]
    ReviewerUI[Reviewer workspace\npending queue · decision]
    ChatUI[RAG Chat · citations]
    TrackUI[Workflow Tracking]
  end

  subgraph API[Application layer · FastAPI]
    Routes[Claims · reviews · tracking · chat routes]
    Auth[Role validation\nfail closed]
    AssessmentSvc[Assessment orchestration]
    ChatSvc[RAG service]
  end

  subgraph Workflow[Assessment workflow · LangGraph]
    Prepare[Load claim + deterministic checks]
    Supervisor[Supervisor selects specialists]
    Policy[Policy specialist]
    Evidence[Evidence specialist]
    Combine[Combine findings\npreliminary assessment only]
    Interrupt[Human-review interrupt / resume]
  end

  subgraph Retrieval[Knowledge retrieval]
    Access[Role access filter\napplied before model context]
    Hybrid[Hybrid retrieval\ndense Chroma + BM25\n(RRF fusion)]
    Generate[Gemini structured generation\nwith grounded citations]
  end

  subgraph Stores[Data and persistence]
    Structured[(Structured claims + reference data\nJSON / SQLite repository)]
    Chroma[(Persistent Chroma\nvector index)]
    ReviewDB[(SQLite review store\nrequests · decisions · tracking)]
    Checkpoints[(SQLite LangGraph checkpoints)]
    ChatMemory[(Process-local bounded chat history\nuser + role + session; not durable)]
  end

  Officer --> Gateway
  Reviewer --> Gateway
  Gateway --> OfficerUI
  Gateway --> ReviewerUI
  Gateway --> ChatUI
  Gateway --> TrackUI
  OfficerUI & ReviewerUI & ChatUI & TrackUI <-->|HTTP + trusted identity headers| Routes
  Routes --> Auth
  Auth --> AssessmentSvc
  Auth --> ChatSvc

  AssessmentSvc --> Prepare
  Prepare <--> Structured
  Prepare --> Supervisor
  Supervisor --> Policy
  Supervisor --> Evidence
  Policy --> Access
  Evidence --> Access
  Access --> Hybrid
  Hybrid <--> Chroma
  Policy --> Generate
  Evidence --> Generate
  ChatSvc --> ChatMemory
  ChatSvc --> Access
  Generate --> ChatSvc
  Generate --> Combine
  Combine --> ReviewDB
  Combine --> Checkpoints
  Combine -->|draft returned to officer| OfficerUI
  OfficerUI -->|explicit send-for-review| ReviewDB
  ReviewDB -->|pending queue| ReviewerUI
  ReviewerUI -->|reviewer decision + optional reason| ReviewDB
  ReviewDB -->|tracking and decision history| TrackUI
  ReviewDB -. resume state .-> Interrupt
  Interrupt -. reviewer action .-> Combine

  subgraph Ingestion[Offline indexing · CLI]
    SourceDocs[PDF knowledge base]
    Extract[Extract page text\n(pypdf)]
    Chunk[Chunk documents\nwith citation metadata]
    Embed[Gemini embeddings]
  end
  SourceDocs --> Extract --> Chunk --> Embed --> Chroma

  classDef user fill:#f3f4f6,stroke:#64748b,color:#111827
  classDef ui fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
  classDef api fill:#ede9fe,stroke:#7c3aed,color:#3b0764
  classDef workflow fill:#fef3c7,stroke:#d97706,color:#78350f
  classDef retrieval fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef data fill:#fce7f3,stroke:#db2777,color:#831843
  classDef ingestion fill:#e2e8f0,stroke:#475569,color:#0f172a
  class Users user
  class UI ui
  class API api
  class Workflow workflow
  class Retrieval retrieval
  class Stores data
  class Ingestion ingestion
```

## How to read the flow

1. **Claims assessment:** an officer loads a claim; Python rules calculate policy-period/coverage and an indicative repair estimate. LangGraph coordinates policy and evidence checks, using role-filtered retrieval where reference text is needed.
2. **Human review:** the generated assessment is a draft. The officer explicitly sends it to the reviewer queue; a reviewer records the consequential decision. SQLite stores the request and decision history; LangGraph checkpoints support workflow resume.
3. **RAG Chat:** the API validates the role, loads bounded process-local conversation context, filters accessible sources before retrieval, and returns a grounded answer with citations. Chat history is not persisted.
4. **Knowledge updates:** the CLI extracts PDF page text, chunks it with source metadata, creates embeddings, and writes the persistent Chroma index. Structured claims, rules, evidence requirements, and rate cards are kept separately from the vector index.

## Important boundaries

- The API trusts identity headers only when supplied by a trusted gateway that strips client-provided copies; it should not be exposed directly to an untrusted network.
- Officers and reviewers have different document access scopes; unknown roles fail closed. Historical claims are examples, not policy authority.
- The assistant prepares preliminary assessments only. It does not autonomously approve, reject, settle claims, or authorize repairs.
- Runtime integrations (Gemini, Chroma, and LangGraph persistence) require the configured environment and credentials.

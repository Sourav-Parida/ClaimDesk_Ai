# KnowledgeHub data layout

- `knowledge_base/`: source documents for retrieval. PDF files are the ingestion source; paired TXT files are inspection mirrors and must not be ingested again.
- `reference_data/`: structured business records used by deterministic tools.
- `evaluation/`: retrieval, generation, tool and workflow test cases.
- `metadata/`: document provenance and dataset inventory.
- `chroma/`: generated persistent vector database; created by the ingestion command and not part of the source dataset.

Policy validity dates are authoritative in `reference_data/policy_schedules.json`. Policy PDF metadata dates may therefore be null. Historical claim documents are contextual examples only, never binding policy rules.

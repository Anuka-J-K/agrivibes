# Architecture of the extended AgriVibe

The new parts are the **Language Layer** (Case 7, orange) and the **Safety Net** guards (Case 3, red). Everything else is the baseline.

```mermaid
flowchart TD
    Farmer([Farmer's browser]) -->|port 7860, public| FE[Gradio frontend]
    FE -->|POST /chat, internal network| CS

    subgraph Backend [Backend: FastAPI, port 8000, not public]
        CS[ChatService.chat] --> DET{detect_language<br/>Sinhala or English?}
        DET -->|si| QE[question_to_english<br/>hide NIC/phone, then translate]
        DET -->|en| PIC
        QE --> PIC

        subgraph Orchestrator [Orchestrator agent + middleware]
            PIC[PromptInjectionCheck<br/>refuse before any model call] --> MOD[OpenAI moderation]
            MOD --> PII[NIC + phone PIIMiddleware]
            PII --> ORCH[Orchestrator model<br/>picks specialists]
        end

        ORCH --> W[Weather Agent]
        ORCH --> FC[Farm Context Agent]
        ORCH --> K[Knowledge Agent<br/>FieldOracle]
        ORCH --> A[Advisory Agent<br/>dose check]
        K --> FENCE[PassageFence<br/>remove instruction-like lines]

        ORCH --> ANS{Was the question Sinhala?}
        ANS -->|yes| AS[answer_in_sinhala<br/>translate + number check]
        ANS -->|no| OUT
        AS -->|numbers match| OUT[redact_pii on answer + findings]
        AS -->|number changed| ENG[English answer + note] --> OUT
    end

    W --> FS[FieldSat MCP server, port 8001, not public]
    FC --> FS
    FS --> COP[(Copernicus satellite + weather APIs)]
    FENCE --> PC[(Pinecone vector store)]
    QE -.-> OAI[(OpenAI)]
    AS -.-> OAI
    ORCH -.-> OAI
    CS -.->|traces, masked| LF[(Langfuse)]
    OUT --> FE

    classDef lang fill:#ffe0b2,stroke:#e65100,color:#000
    classDef safety fill:#ffcdd2,stroke:#b71c1c,color:#000
    class DET,QE,ANS,AS,ENG lang
    class PIC,PII,FENCE,OUT safety
```

## Where it runs

All three services run with Docker Compose on one AWS EC2 instance (t3.small, Ubuntu, Sydney region). Only the frontend's port 7860 is open to the internet. SSH (port 22) is open only to the developer's IP. The backend and FieldSat talk to each other on Docker's private network. Secrets live only in `.env` on the server.

## One Sinhala message, step by step

1. The farmer types a Sinhala question in the Gradio page.
2. `detect_language` finds it is Sinhala (`si`).
3. NIC/phone numbers are hidden; the question is translated to English (`translate-to-english` in Langfuse).
4. The Safety Net checks the English question. An attack ends here with a refusal.
5. The orchestrator calls the same specialists it would for the English question.
6. The English answer is translated to Sinhala (`translate-to-sinhala`) and the numbers are checked.
7. The answer, with `language: "si"` and the list of guardrails that fired, goes back to the page.

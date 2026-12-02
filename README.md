# Projeto 3 — API REST Híbrida com Containers e Banco de Dados

> **Status:** PEI 2 — API REST implementada, containerizada com Docker, validada por testes automatizados, pipeline CI/CD e publicada em nuvem com custo zero (**Render Web Service + Supabase PostgreSQL**).

### Links Ativos em Nuvem (Produção / MVP)
- **API REST (Render Web Service):** [https://fsa-hardware-api.onrender.com](https://fsa-hardware-api.onrender.com)
- **Swagger UI (`/docs/`):** [https://fsa-hardware-api.onrender.com/docs/](https://fsa-hardware-api.onrender.com/docs/)
- **Healthcheck (`/health`):** [https://fsa-hardware-api.onrender.com/health](https://fsa-hardware-api.onrender.com/health)
- **Frontend Web (Vercel):** [https://fsahardware.vercel.app](https://fsahardware.vercel.app)

API REST de gerenciamento de catálogo e estoque desenvolvida para a **FSA Hardware & Peripherals**, utilizando Python 3.11, Flask, Gunicorn, Docker, autenticação JWT e documentação interativa OpenAPI/Swagger.

---

## Sumário

- [1. Equipe e Gestão Ágil](#1-equipe-e-gestão-ágil)
- [2. Domínio do Negócio e Alinhamento com Infraestrutura](#2-domínio-do-negócio-e-alinhamento-com-infraestrutura)
- [3. Arquitetura, System Design e Container Registry](#3-arquitetura-system-design-e-container-registry)
- [4. Stack Tecnológica e Decisões Arquiteturais](#4-stack-tecnológica-e-decisões-arquiteturais)
- [5. Segurança em Nuvem, DNS e Criptografia](#5-segurança-em-nuvem-dns-e-criptografia)
- [6. Planejamento de Escalonamento](#6-planejamento-de-escalonamento)
- [7. Custos e Limites Reais do Free Tier](#7-custos-e-limites-reais-do-free-tier)
- [8. Modelo Relacional e Contrato da API](#8-modelo-relacional-e-contrato-da-api)
- [9. Execução Local, Testes e Deploy Cloud](#9-execução-local-testes-e-deploy-cloud)
- [10. Evidências de Deploy e Validação (PEI 2)](#10-evidências-de-deploy-e-validação-pei-2)

---

## 1. Equipe e Gestão Ágil

| Integrante | Papel Principal | Responsabilidades |
|---|---|---|
| **Guilherme Brito** | Arquitetura Backend & Autenticação | Estrutura da aplicação (`create_app`), configuração por ambiente, autenticação JWT HS256 e padronização de envelopes/erros |
| **Maria Ellen** | Modelagem Relacional & Regras de Negócio | Schema SQLAlchemy, migrações Alembic (`Flask-Migrate`), CRUD de categorias/produtos e movimentação transacional de estoque |
| **Daniel Marques C.** | Containerização, CI/CD & Deploy Cloud | `Dockerfile` não-root, `docker-compose.yml`, pipeline GitHub Actions (lint, testes, build e smoke test) e configuração Render/Supabase |
| **William Costa** | Documentação OpenAPI & Qualidade | Especificação Swagger em `/docs/`, suíte de testes (`pytest` + cobertura), documentação arquitetural e coleta de evidências |

### Fluxo de Trabalho e Metodologia Ágil

- **Gestão de Tarefas (Kanban / GitHub Issues):** demandas quebradas em histórias técnicas (autenticação, schema/migrações, CRUD de produtos, estoque transacional, CI/CD e deploy), acompanhadas em colunas *To Do → In Progress → Review → Done*.
- **Estratégia de Branches e Pull Requests:** desenvolvimento isolado em branches temáticas (`feat/*`, `fix/*`, `docs/*`, `chore/*`) com integração em `main` condicionada à aprovação do workflow de CI.
- **Commits Semânticos (Conventional Commits):** histórico padronizado com prefixos `feat:`, `fix:`, `docs:`, `chore:` e `test:`, facilitando rastreabilidade e auditoria das entregas.

---

## 2. Domínio do Negócio e Alinhamento com Infraestrutura

A **FSA Hardware & Peripherals** precisa centralizar o catálogo de periféricos (mouses, teclados, monitores), precificação e controle de saldo de estoque para atendimento de vendas e reposições por múltiplos operadores simultâneos.

### Como o Negócio Orienta a Infraestrutura

| Demanda do Negócio | Característica de Carga | Decisão de Infraestrutura e Código |
|---|---|---|
| **Vitrine e consulta de catálogo** | *Read-heavy* (múltiplas listagens e buscas por nome, SKU, faixa de preço e categoria) | Rotas públicas paginadas (`page`, `per_page`), índices no PostgreSQL (`sku`, `category_id`, `email`) e `joinedload` no SQLAlchemy para evitar consultas N+1 |
| **Movimentação de entrada e saída (`IN`/`OUT`)** | *Write-critical* (operações concorrentes não podem vender item sem saldo — *overselling*) | Banco **PostgreSQL gerenciado (Supabase)** com transações **ACID**, `CheckConstraint` no nível do banco (`price >= 0`, `quantity >= 0`, `quantity > 0`) e bloqueio pessimista de linha (`SELECT ... FOR UPDATE`) em `routes/products.py` |
| **Rastreabilidade e auditoria de loja** | Histórico permanente de quem movimentou cada item e preservação de catálogo | Tabela `stock_movements` vinculada a `user_id` e `product_id`, combinada à **exclusão lógica** (`active = false`) em `DELETE /api/v1/products/<id>` |
| **Operação multi-operador sem estado local** | Requisições REST independentes vindas de frontend, mobile ou Postman | Container **stateless** atrás do balanceador do Render usando tokens **JWT** autocontidos, sem sessão em memória ou arquivo local |

### Regras de Negócio Implementadas

- `sku` é obrigatório, normalizado em maiúsculas e único no catálogo;
- `name` e `category_id` são obrigatórios e a categoria referenciada deve existir;
- `price` não pode ser negativo (`price >= 0`);
- `quantity` inicial não pode ser negativa (`quantity >= 0`);
- leituras de catálogo (`GET /api/v1/categories` e `GET /api/v1/products`) são públicas;
- escrita de categorias/produtos e movimentações de estoque exigem header `Authorization: Bearer <token>`;
- movimentações de saída (`OUT`) são bloqueadas com HTTP `409 Conflict` (`INSUFFICIENT_STOCK`) caso o saldo disponível seja menor que a quantidade solicitada;
- produtos inativos (`active = false`) não aparecem na listagem padrão e não aceitam movimentação de estoque;
- categorias com produtos vinculados não podem ser excluídas (`409 Conflict`).

---

## 3. Arquitetura, System Design e Container Registry

![System Design e Arquitetura Cloud](docs/arch/system-design.png)

### Esclarecimento sobre o Provedor PaaS e o Container Registry

1. **Render Web Service é uma PaaS independente:** o Render **não** faz parte do Google Cloud Platform (GCP) nem da AWS. Ele atua como plataforma gerenciada própria (*Platform as a Service*) responsável por construir, hospedar e rotear o container Docker da API.
2. **Container Registry interno (dispensa Artifact Registry/Docker Hub no MVP):** quando um commit chega na branch `main` do GitHub, o próprio Render clona o repositório, executa o `docker build` a partir do `Dockerfile` e armazena a imagem resultante em seu **Container Registry privado interno**, fazendo o deploy em seguida. Isso elimina custos extras de armazenamento/egress do Google Artifact Registry e simplifica o fluxo no plano gratuito. Em uma arquitetura multi-cluster ou multi-cloud futura, o pipeline pode publicar imagens versionadas no GitHub Container Registry (GHCR) ou Artifact Registry.
3. **Separação Local vs. Cloud:**
   - **Local (`docker-compose.yml`):** sobe dois containers (`api` + `db` PostgreSQL 16 Alpine) em rede privada do Docker Compose, usando variáveis de ambiente locais (`sslmode=disable`).
   - **Cloud (Produção):** o Render executa **apenas o container da API** (`FLASK_ENV=production`), conectando-se via TCP com TLS obrigatório (`sslmode=require`) ao PostgreSQL gerenciado no **Supabase**.

### Fluxo Transacional de Movimentação de Estoque

```mermaid
sequenceDiagram
    autonumber
    actor Op as Operador (Cliente)
    participant Edge as Render Edge (DNS + HTTPS)
    participant API as Flask + Gunicorn (Docker)
    participant DB as Supabase PostgreSQL (TLS)

    Op->>Edge: POST /api/v1/products/1/stock (Bearer JWT)
    Edge->>API: Encaminha requisição após terminação TLS
    API->>API: Valida JWT HS256 e payload (type=OUT, quantity=5)
    API->>DB: BEGIN TRANSACTION + SELECT ... FOR UPDATE (inventory)
    alt Saldo insuficiente
        DB-->>API: quantity < 5
        API->>DB: ROLLBACK
        API-->>Op: 409 Conflict (INSUFFICIENT_STOCK)
    else Saldo suficiente
        API->>DB: UPDATE inventory SET quantity = quantity - 5
        API->>DB: INSERT INTO stock_movements (IN/OUT, user_id)
        API->>DB: COMMIT
        API-->>Op: 201 Created {"data": {"quantity": ...}}
    end
```

---

## 4. Stack Tecnológica e Decisões Arquiteturais

| Camada | Tecnologia / Versão | Papel na Arquitetura |
|---|---|---|
| **Linguagem & Runtime** | Python `3.11` (`python:3.11-slim`) | Base enxuta para imagem Docker de produção |
| **Framework Web** | Flask `3.1.0` | Roteamento REST em blueprints (`/api/v1/auth`, `/categories`, `/products`) |
| **Servidor WSGI** | Gunicorn `23.0.0` | Execução multi-worker/multi-thread atrás do proxy reverso do Render |
| **ORM & Banco** | Flask-SQLAlchemy `3.1.1` + `psycopg[binary] >= 3.2.3` | Mapeamento relacional, pool com `pool_pre_ping` e driver PostgreSQL v3 |
| **Migrações** | Flask-Migrate `4.1.0` (Alembic) | Versionamento determinístico do schema (`migrations/versions/`) |
| **Autenticação** | Flask-JWT-Extended `4.7.1` + `werkzeug.security` | Emissão/validação de JWT (`HS256`) e hash seguro de senhas |
| **Documentação API** | Flasgger `0.9.7.1` (OpenAPI 2.0 / Swagger UI) | Especificação interativa em `/docs/` e `/apispec_1.json` |
| **Qualidade & Testes** | Pytest `8.3.4`, `pytest-cov 6.0.0`, Ruff | Suíte automatizada de testes, cobertura e lint estático |
| **Container & Orquestração Local** | Docker + Docker Compose | Empacotamento reproduzível não-root e ambiente local isolado |
| **CI/CD** | GitHub Actions | Validação automática em `push`/`PR` para `main` (Ruff, Pytest, Docker Build e Smoke Test) |
| **Hospedagem Backend (PaaS)** | Render Web Service (Free) | Build via Dockerfile, registry interno, DNS e HTTPS gerenciados |
| **Banco Gerenciado (DBaaS)** | Supabase PostgreSQL (Free) | Persistência relacional gerenciada com SSL/TLS |

### Alternativas Avaliadas e Descartadas

- **Google Cloud Run:** não utilizado; a plataforma escolhida foi o Render Web Service para evitar dependência de faturamento no GCP e custos residuais no Artifact Registry.
- **Neon / Arquitetura com dois bancos:** descartados; catálogo, preços e movimentação de estoque compartilham o mesmo limite transacional ACID, e usar um único banco no Supabase reduz complexidade operacional e pontos de falha.
- **Supabase Auth:** não utilizado; a autenticação JWT foi implementada diretamente na API Flask para demonstrar controle completo de hash de senha, claims e autorização no backend.

---

## 5. Segurança em Nuvem, DNS e Criptografia

### DNS e Terminação TLS na Borda (Registros Tipo A, CNAME e WAF)

- Ao publicar o serviço no Render, a plataforma provisiona automaticamente o registro DNS público no domínio gerenciado **`<servico>.onrender.com`**, apontado para a camada de borda (*Edge / Reverse Proxy*) do provedor.
- A borda do Render realiza **terminação TLS (HTTPS na porta 443)** com emissão e renovação automática de certificados digitais via **Let's Encrypt**, além de mitigação padrão contra ataques DDoS nas camadas L3/L4, encaminhando o tráfego interno para o container na porta `$PORT` (`8000`).
- **Estratégia de Roteamento DNS (Registros Tipo A e CNAME) e WAF:**
  - **Domínio Raiz / Apex (`fsahardware.com.br` — Frontend na Vercel):** configurado via **Registro Tipo `A`** apontando para o Anycast IP da Vercel (`76.76.21.21`), garantindo resolução direta na CDN Edge mais próxima do usuário.
  - **Subdomínio da Aplicação (`app.fsahardware.com.br` — Frontend):** configurado via **Registro Tipo `CNAME`** apontando para `cname.vercel-dns.com`.
  - **Subdomínio da API (`api.fsahardware.com.br` — Backend no Render):** configurado via **Registro Tipo `CNAME`** apontando para `<servico>.onrender.com`, com proxy reverso e **WAF (Web Application Firewall)** na borda (Cloudflare / Render Edge) aplicando proteção contra DDoS, inspeção HTTP, rate limiting e validação estrita de origens permitidas via `CORS_ORIGINS`.

### Controles Implementados no MVP vs. Evoluções Futuras

| Camada | Implementado no MVP (Custo Zero) | Sugerido para Evolução Futura (Fora do MVP por Custo) |
|---|---|---|
| **DNS & Borda** | Subdomínio `*.onrender.com` com HTTPS automático (Let's Encrypt) | Domínio customizado (`api.fsahardware.com.br`), DNSSEC e CDN/WAF dedicado (ex.: Cloudflare Pro / AWS WAF) |
| **Trânsito (In-Transit)** | Cliente → Render via HTTPS; Render → Supabase via TCP com TLS obrigatório (`sslmode=require` na `DATABASE_URL`) | **mTLS** (autenticação mútua por certificado cliente) entre serviço e banco |
| **Rede & Isolamento** | Banco acessado exclusivamente pelo backend; `.env` fora do Git; Postgres do Compose isolado | Rede privada (**VPC / Private Link**) sem endpoint público do banco e regras restritivas de *allowlist* por IP fixo |
| **Identidade & Acessos (IAM)** | JWT `HS256` com expiração configurável, hash de senha (`scrypt`/`pbkdf2`), RBAC (`operator`/`admin`), container rodando como usuário não-root (`appuser`) e **sem exposição de `anon key` do Supabase** | Provedor OAuth2/OIDC corporativo, rotação automática de segredos via **KMS / Vault** e rate limiting distribuído com Redis |
| **Gestão de Segredos** | `DATABASE_URL`, `JWT_SECRET_KEY` e `SECRET_KEY` injetados via *Environment Variables* no Render; `ProductionConfig` bloqueia inicialização se ausentes | Segregação de cofres por ambiente (*staging* vs. *production*) e auditoria centralizada (SIEM) |

---

## 6. Planejamento de Escalonamento

A operação da FSA Hardware & Peripherals apresenta demanda concentrada em horários comerciais e picos sazonais (campanhas promocionais, Black Friday e entrada em lote de fornecedores).

### Estratégias Aplicadas e Planejadas

- **Escalonamento Horizontal (Stateless):** a API não mantém sessões nem uploads em disco local. Como o estado de autenticação trafega assinado no JWT e a persistência fica centralizada no Supabase, novas réplicas do container podem ser adicionadas atrás do Load Balancer do Render sem perda de sessão.
- **Escalonamento Vertical e Ajuste de Concorrência:** o `Dockerfile` parametriza `GUNICORN_WORKERS` (padrão `2`) e `GUNICORN_THREADS` (padrão `2`), permitindo ajustar o uso de CPU/RAM conforme o upgrade de instância. No banco, o SQLAlchemy utiliza `pool_pre_ping=True`, `pool_recycle=300` e tamanho de pool configurável (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`) para trabalhar em conjunto com o pooler **Supavisor (PgBouncer)** do Supabase.

### Faixas de Carga (Ranges de RPS) e Fases de Evolução

| Faixa de Carga (RPS) | Fase Arquitetural | Configuração de Infraestrutura | Comportamento de Escala e Banco |
|---|---|---|---|
| **1 a 15 RPS**<br>*(Até ~50 mil req/hora)* | **Fase 1 — MVP Acadêmico (Free Tier)** | • 1 container stateless no **Render Free** (`0.1 vCPU`, `512 MB RAM`)<br>• `GUNICORN_WORKERS=2`, `GUNICORN_THREADS=2`<br>• **Supabase Free** + Frontend na **Vercel Edge** | Paginação obrigatória (`per_page <= 100`), índices B-Tree (`sku`, `category_id`, `email`) e `joinedload` evitando N+1. Sujeito a *cold start* após 15 min ocioso. |
| **15 a 150 RPS**<br>*(Picos comerciais)* | **Fase 2 — Crescimento Comercial** | • Instância *Always-On* (**Render Starter/Standard**)<br>• Autoscaling horizontal: **2 a 4 réplicas** de container (`CPU > 70%`)<br>• Cache **Redis** para `GET /products` e `GET /categories` | Conexão via **Supavisor Transaction Pooler (porta `6543`)** suportando até 200 conexões simultâneas sem exaurir o PostgreSQL. |
| **150 a 1.000+ RPS**<br>*(Black Friday / Lote)* | **Fase 3 — Alta Disponibilidade** | • **4 a 10+ réplicas** em Auto Scaling Group / Cloud Run<br>• **WAF dedicado** (Cloudflare Pro / Cloud Armor)<br>• CDN cacheando vitrine pública na borda | **Read Replicas** no PostgreSQL separando leituras de catálogo (`GET`) das transações ACID de estoque (`POST /stock` com `SELECT ... FOR UPDATE`), Multi-AZ e backups PITR. |

### Escolha e Justificativa de Região de Datacenter (`sa-east-1` vs. `us-east-1`)

- **Banco de Dados (Supabase PostgreSQL) em `sa-east-1` (São Paulo, Brasil):** selecionado no plano gratuito do Supabase por oferecer menor latência de rede para operadores no Brasil (~15–25 ms em conexões nacionais) e conformidade com residência de dados locais (LGPD), sem custo adicional no Free Tier do Supabase.
- **Runtime de Computação (Render Web Service) em `us-east-1` (Virginia / Ohio, EUA):** o Render Free opera em regiões norte-americanas (`us-east` / `us-west`). Essa escolha elimina o ágio de ~30% a 45% cobrado por provedores tradicionais (AWS/GCP) em instâncias de computação em `sa-east-1`, mantendo latência total de requisição REST dentro de ~120–180 ms (imperceptível para operações de catálogo e estoque) e custo zero.
- **Em cenário de produção crítica de baixa latência (< 50 ms ponta a ponta):** tanto o runtime de containers (ex.: AWS ECS / GCP Cloud Run) quanto o banco gerenciado são co-localizados na mesma região **`sa-east-1` (São Paulo)** para eliminar a latência intercontinental entre API e banco de dados.

---

## 7. Custos e Limites Reais do Free Tier

O projeto opera com **custo zero** durante a demonstração acadêmica dentro das cotas gratuitas abaixo (referência oficial das plataformas):

| Serviço | Plano | Limites Reais do Plano Gratuito | Comportamento / Risco Operacional |
|---|---|---|---|
| **Render Web Service** | Free (`US$ 0/mês`) | • **512 MB RAM** e **0.1 vCPU**<br>• **750 horas/mês** de execução por workspace<br>• **100 GB/mês** de largura de banda | Entra em suspensão (*spin-down*) após **15 min sem tráfego**, gerando *cold start* de ~30–50 s na primeira requisição; disco local é efêmero |
| **Supabase PostgreSQL** | Free (`US$ 0/mês`) | • **500 MB** de armazenamento de banco<br>• **5 GB/mês** de *egress* (saída de dados)<br>• Até **2 projetos** gratuitos ativos<br>• Limite de conexões (~60 diretas / ~200 pooler) | **Pausa automática após 7 dias** sem atividade; sem backups automáticos PITR; acima das cotas exige upgrade |
| **GitHub Actions** | Free (`US$ 0/mês`) | • **Ilimitado** em repositórios públicos<br>• **2.000 min/mês** e **500 MB** de artefatos em repositórios privados | Execuções simultâneas limitadas pelos runners padrão do GitHub |
| **DNS e HTTPS (`*.onrender.com`)** | Incluso (`US$ 0/mês`) | • Subdomínio padrão e certificado Let's Encrypt automáticos | Domínio personalizado exige compra de domínio próprio no registrador |

### Quando o Projeto Passa a Gerar Custo?

- **Eliminar *cold start* ou aumentar CPU/RAM:** upgrade para **Render Starter** (a partir de **US$ 7/mês** por serviço).
- **Evitar pausa de 7 dias, superar 500 MB de banco ou 5 GB de egresso:** upgrade para **Supabase Pro** (a partir de **US$ 25/mês** por projeto).
- **Recursos corporativos extras:** contratação de domínio próprio (anuidade), Redis gerenciado, WAF dedicado ou rede privada VPC.

### Estimativa Formal de Custos em Produção (Comparativo FinOps: PaaS Atual vs. AWS / GCP Pricing Calculator)

Para demonstrar a previsibilidade financeira do escopo em produção contínua (*24/7 Always-On*, sem *cold start*, atendendo **15 a 150 RPS** e ~1,5 milhão de requisições/mês), a tabela abaixo compara o custo da arquitetura escolhida com o dimensionamento equivalente nas calculadoras oficiais (**[AWS Pricing Calculator](https://calculator.aws/)** e **[Google Cloud Pricing Calculator](https://cloud.google.com/products/calculator)**):

| Componente da Arquitetura | MVP Atual (Free Tier) | Produção PaaS (Render + Supabase + Vercel) | Equivalente AWS (`us-east-1` / `sa-east-1`) | Equivalente GCP (`us-east1` / `southamerica-east1`) |
|---|---|---|---|---|
| **Frontend Web (Next.js)** | **US$ 0,00/mês**<br>*(Vercel Hobby — 100 GB CDN)* | **US$ 0,00 a 20,00/mês**<br>*(Vercel Hobby / Pro)* | **~US$ 6,50/mês**<br>*(AWS Amplify / CloudFront + S3 — 50 GB)* | **~US$ 5,00/mês**<br>*(Cloud Run / Firebase Hosting + CDN)* |
| **API Container (Docker)** | **US$ 0,00/mês**<br>*(Render Free — 750h, 0.1 vCPU)* | **US$ 7,00/mês**<br>*(Render Starter — 0.5 vCPU, 512 MB, Always-On)* | **~US$ 14,50/mês**<br>*(AWS ECS Fargate: 0.5 vCPU, 1 GB RAM 24/7)* | **~US$ 12,80/mês**<br>*(GCP Cloud Run: min-instances=1, 1 vCPU, 512 MB)* |
| **Banco PostgreSQL Gerenciado** | **US$ 0,00/mês**<br>*(Supabase Free — 500 MB, 5 GB egress)* | **US$ 25,00/mês**<br>*(Supabase Pro — 8 GB disco, 250 GB egress, backups)* | **~US$ 16,80/mês (`us-east-1`)**<br>**~US$ 26,40/mês (`sa-east-1`)**<br>*(Amazon RDS Postgres `db.t4g.micro` 20 GB gp3)* | **~US$ 15,20/mês (`us-east1`)**<br>**~US$ 23,50/mês (`sa-east1`)**<br>*(Cloud SQL Postgres `db-f1-micro` 20 GB SSD)* |
| **Container Registry & Logs** | **US$ 0,00/mês**<br>*(Registry interno Render)* | **US$ 0,00/mês**<br>*(Incluso no Render Starter)* | **~US$ 1,50/mês**<br>*(Amazon ECR 5 GB + CloudWatch Logs)* | **~US$ 1,20/mês**<br>*(Artifact Registry 5 GB + Cloud Logging)* |
| **Custo Mensal Total Estimado** | **US$ 0,00 / mês** | **US$ 32,00 / mês** | **~US$ 39,30 (`us`) a US$ 48,90 (`sa`) / mês** | **~US$ 34,20 (`us`) a US$ 42,50 (`sa`) / mês** |

### Governança FinOps e Mecanismos contra Cobranças Inesperadas

1. **Bloqueio Físico de Faturamento (*Hard Cap* no MVP):** tanto o **Render Free**, o **Supabase Free** quanto a **Vercel Hobby** operam **sem cartão de crédito cadastrado**. Caso qualquer cota gratuita seja atingida (750h de compute, 500 MB de banco ou 5 GB de egress), o serviço suspende temporariamente o tráfego em vez de gerar cobrança excedente (*overage*).
2. **Alertas de Orçamento (*Billing Budgets & Alerts*):** na transição para planos pagos ou AWS/GCP, são configurados alertas automáticos por e-mail/webhook em **50%**, **80%** e **100%** do orçamento mensal (`US$ 35/mês`), além de limite máximo de réplicas no autoscaling (`max_instances = 4`) e paginação limitada no código (`MAX_PER_PAGE = 100`) para impedir que consultas maliciosas gerem explosão de *egress* ou CPU.

---

## 8. Modelo Relacional e Contrato da API

### Diagrama Entidade-Relacionamento

```mermaid
erDiagram
    USERS ||--o{ STOCK_MOVEMENTS : "registra"
    CATEGORIES ||--o{ PRODUCTS : "agrupa"
    PRODUCTS ||--|| INVENTORY : "possui saldo"
    PRODUCTS ||--o{ STOCK_MOVEMENTS : "recebe movimentação"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        datetime created_at
        datetime updated_at
    }
    CATEGORIES {
        int id PK
        string name UK
        datetime created_at
    }
    PRODUCTS {
        int id PK
        string sku UK
        string name
        numeric price
        int category_id FK
        boolean active
        datetime created_at
        datetime updated_at
    }
    INVENTORY {
        int product_id PK, FK
        int quantity
        datetime updated_at
    }
    STOCK_MOVEMENTS {
        int id PK
        int product_id FK
        int user_id FK
        string type
        int quantity
        datetime created_at
    }
```

### Endpoints Implementados

Documentação interativa disponível em **`GET /docs/`** (especificação JSON em `/apispec_1.json`).

| Método | Rota | Auth (JWT) | Finalidade |
|---|---|---|---|
| `GET` | `/health` | Não | Liveness da API e verificação `SELECT 1` no PostgreSQL |
| `GET` | `/docs/` | Não | Interface Swagger UI (OpenAPI 2.0) |
| `POST` | `/api/v1/auth/register` | Não | Cadastro de operador (`role="operator"`) com senha com hash |
| `POST` | `/api/v1/auth/login` | Não | Autenticação e emissão de token JWT (`Bearer`) |
| `GET` | `/api/v1/auth/profile` | Sim | Perfil do usuário autenticado |
| `GET` | `/api/v1/categories` | Não | Listar categorias (paginação + filtro `?q=`) |
| `GET` | `/api/v1/categories/<id>` | Não | Consultar categoria por ID |
| `POST` | `/api/v1/categories` | Sim | Criar categoria |
| `PUT` | `/api/v1/categories/<id>` | Sim | Atualizar categoria |
| `DELETE` | `/api/v1/categories/<id>` | Sim | Remover categoria (bloqueado se houver produtos) |
| `GET` | `/api/v1/products` | Não | Listar produtos ativos (paginação + filtros `q`, `category_id`, `min_price`, `max_price`, `include_inactive`) |
| `GET` | `/api/v1/products/<id>` | Não | Consultar produto e saldo atual |
| `POST` | `/api/v1/products` | Sim | Criar produto, saldo inicial e movimentação `IN` inicial (quando `quantity > 0`) |
| `PUT` | `/api/v1/products/<id>` | Sim | Atualizar dados cadastrais do produto |
| `DELETE` | `/api/v1/products/<id>` | Sim | Inativar produto (exclusão lógica `active=false`) |
| `POST` | `/api/v1/products/<id>/stock` | Sim | Registrar entrada (`IN`) ou saída (`OUT`) transacional de estoque |
| `GET` | `/api/v1/products/<id>/stock/movements` | Sim | Histórico paginado de movimentações de estoque |

### Padrão de Resposta (Envelopes JSON)

Todas as rotas seguem o mesmo contrato de resposta:

- **Sucesso (com paginação opcional em `meta`):**

```json
{
  "data": {
    "id": 1,
    "sku": "MOUSE-001",
    "name": "Mouse Gamer RGB 16000 DPI",
    "price": 149.9,
    "category_id": 1,
    "category_name": "Periféricos",
    "quantity": 20,
    "active": true
  }
}
```

- **Erro padronizado:**

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Estoque insuficiente. Saldo disponível: 3."
  }
}
```

---

## 9. Execução Local, Testes e Deploy Cloud

### Execução com Docker Compose (API + PostgreSQL Local)

```bash
cp .env.example .env
docker compose up --build
# Alternativa para versões legadas do CLI: docker-compose up --build
```

A API ficará disponível em `http://localhost:8000` (Swagger UI em `http://localhost:8000/docs/` e healthcheck em `http://localhost:8000/health`), aplicando automaticamente as migrações no PostgreSQL do Compose (`RUN_MIGRATIONS=true`).

### Execução Local com Ambiente Virtual Python

```bash
python -m venv venv
# Linux/macOS: source venv/bin/activate
# Windows (PowerShell): .\venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install ruff
```

### Lint e Suíte de Testes

```bash
ruff check .
pytest -v --cov=. --cov-report=term-missing
```

### Deploy na Nuvem (Supabase + Render)

1. **Supabase:** criar projeto PostgreSQL, copiar a *Connection String* (preferencialmente **Transaction/Session Pooler** compatível com IPv4) garantindo `?sslmode=require` ao final.
2. **Render Web Service:** conectar o repositório GitHub selecionando **Runtime: Docker**, **Instance Type: Free**, **Health Check Path: `/health`** e configurar as variáveis de ambiente:
   - `FLASK_ENV=production`
   - `RUN_MIGRATIONS=true`
   - `DATABASE_URL=<uri_supabase_com_sslmode_require>`
   - `JWT_SECRET_KEY=<chave_aleatoria_forte>`
   - `SECRET_KEY=<chave_aleatoria_forte>`

### Pipeline CI/CD (`.github/workflows/ci.yml`)

Em todo `push` ou `pull_request` para `main`, o GitHub Actions executa automaticamente:
1. `ruff check .` (análise estática);
2. `pytest --cov=. --cov-report=term-missing` (suíte completa com cobertura);
3. `docker build --tag pei-api-rest:ci .` (build da imagem de produção);
4. Smoke test iniciando o container real e validando `/health` e `/apispec_1.json`.

---

## 10. Evidências de Deploy e Validação (PEI 2)

- **Deploy Ativo da API (Render):** [https://fsa-hardware-api.onrender.com](https://fsa-hardware-api.onrender.com) ([`/health`](https://fsa-hardware-api.onrender.com/health) · [`/docs/`](https://fsa-hardware-api.onrender.com/docs/))
- **Frontend Integrado (Vercel):** [https://fsahardware.vercel.app](https://fsahardware.vercel.app)

As capturas de tela da operação em nuvem estão organizadas em [`docs/evidencias/`](docs/evidencias/README.md):

| # | Evidência | Arquivo |
|---|---|---|
| 1 | **Render Web Service (Live):** serviço Docker ativo no plano Free com URL pública [`fsa-hardware-api.onrender.com`](https://fsa-hardware-api.onrender.com) | [`01-render-web-service-live.png`](docs/evidencias/01-render-web-service-live.png) |
| 2 | **Variáveis de Ambiente (Redigidas):** `DATABASE_URL`, `JWT_SECRET_KEY` e `SECRET_KEY` configuradas sem exposição de valores | [`02-render-env-vars-redacted.png`](docs/evidencias/02-render-env-vars-redacted.png) |
| 3 | **Supabase PostgreSQL:** tabelas `users`, `categories`, `products`, `inventory` e `stock_movements` criadas via migração | [`03-supabase-tables.png`](docs/evidencias/03-supabase-tables.png) |
| 4 | **GitHub Actions (Backend & Frontend):** pipelines verdes validando lint, testes, typecheck, build e smoke test | [`04-github-actions-green-pt-1.png`](docs/evidencias/04-github-actions-green-pt-1.png) · [`04-github-actions-green-pt-2.png`](docs/evidencias/04-github-actions-green-pt-2.png) |
| 5 | **Swagger UI e CRUD Funcional:** `/docs/` público e fluxo autenticado de cadastro, listagem e movimentação de estoque | [`05-swagger-ui-crud.png`](docs/evidencias/05-swagger-ui-crud.png) |

---

## Referências Oficiais

- [Render — Documentação de Web Services e Docker](https://render.com/docs/docker)
- [Render — Limites do Plano Gratuito](https://render.com/docs/free)
- [Supabase — Documentação e Pooler PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [GitHub Actions — Documentação](https://docs.github.com/actions)
- [Flask — Documentação](https://flask.palletsprojects.com/)
- [Docker — Documentação](https://docs.docker.com/)

**Licença:** uso acadêmico.

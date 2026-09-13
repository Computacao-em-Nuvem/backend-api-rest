# Projeto 3: API REST Híbrida com Containers e Banco de Dados

## Alunos Responsáveis:
- Daniel Marques Carvalho
- Guilherme Brito dos Santos
- Maria Ellen de Jesus Pedreira Santana
- William Costa Correia

## 1. Descrição do projeto:
API REST para gerenciamento de catálogo/estoque (CRUD de Produtos, Quantidades e Preços).

## 2. Arquitetura e System Design
![System Design](docs/system-design.png)

* **Compute (PaaS):** Render Web Services / Google Cloud Run executando container stateless.
* **Database (DBaaS):** Neon / Supabase (PostgreSQL Serverless gerenciado com PgBouncer integrado).
* **Camada de Borda:** Load Balancer do Render gerenciando terminação TLS/HTTPS automática.

## 3. Planejamento de Segurança Cloud
* **Injeção Dinâmica de Segredos:** Nenhuma credencial ou URL sensível hardcoded. Todas as configurações providas via Variáveis de Ambiente (`DATABASE_URL`, `PORT`).
* **Tráfego Cifrado (End-to-End):** 
  * Cliente $\leftrightarrow$ PaaS via HTTPS/TLS (porta 443).
  * PaaS $\leftrightarrow$ PostgreSQL via TCP com TLS forçado (`sslmode=require`).
* **Isolamento de Portas:** Execução via Connection Pooler (PgBouncer - porta 6543) com pooling transacional, restringindo o uso de credenciais diretas (porta 5432).

## 4. Planejamento de Escalonamento & Resiliência
* **Scale-to-Zero & Cold Starts:** Utilização de instâncias Free Tier que entram em repouso por inatividade. A aplicação é totalmente stateless, permitindo inicialização rápida.
* **Connection Pooling:** O PgBouncer mitiga a exaustão de conexões do PostgreSQL durante picos de concorrência ou reativações do container.
* **Health Check & Keep-Alive:** Endpoint `/health` para sondas de liveness da plataforma e monitoramento periódico (ex: UptimeRobot).

## 5. Estimativa de Custo Zero (Free Tier Breakdown)
| Componente | Provedor / Serviço | Tier Selecionado | Custo Estimado |

| **API Runtime** | Render (Web Service) / Cloud Run | Free Tier (0.1 CPU, 512 MB RAM) | **$0,00/mês** |
| **Banco de Dados** | Neon / Supabase | Free Tier (Postgres Serverless) | **$0,00/mês** |
| **CI/CD** | GitHub Actions | 2.000 min/mês (Público: Ilimitado) | **$0,00/mês** |
| **Total Previsto** | - | - | **$0,00** |

## 6. Diferenciais Escolhidos
1. **Documentação OpenAPI/Swagger (`/docs`):** Interface interativa para teste e validação de contratos da API.
2. **CI/CD com GitHub Actions:** Pipeline automatizado validando linter, tipagem e build da imagem Docker a cada push na branch `main`.
3. **Health Check Endpoint (`/health`):** Sonda de integridade para balanceamento de carga e observabilidade.

## Endpoints Planejados (CRUD)
| Método | Rota | Descrição | Status HTTP Esperado |

| `GET` | `/health` | Liveness / Probe de Integridade | 200 OK |
| `GET` | `/docs` | Documentação OpenAPI / Swagger | 200 OK |
| `POST` | `/produtos` | Cadastrar novo produto no estoque | 201 Created |
| `GET` | `/produtos` | Listar catálogo de produtos | 200 OK |
| `GET` | `/produtos/:id` | Buscar produto por ID | 200 OK / 404 Not Found |
| `PUT` | `/produtos/:id` | Atualizar dados e saldo de estoque | 200 OK / 404 Not Found |
| `DELETE` | `/produtos/:id` | Remover produto do catálogo | 204 No Content |
# Projeto 3 — API REST híbrida com containers e banco de dados

> **Status:** PEI 1 — planejamento arquitetural. A implementação completa, os testes de integração e o deploy público serão realizados na próxima etapa.

## 1. Objetivo e domínio

A FSA Hardware & Peripherals precisa centralizar o catálogo de periféricos, preços e estoque. O projeto propõe uma API REST para que operadores autenticados cadastrem produtos, consultem o catálogo e registrem entradas e saídas de estoque.

### Regras de negócio planejadas

- `sku` é obrigatório e único;
- nome do produto é obrigatório;
- preço não pode ser negativo;
- quantidade não pode ser negativa;
- categoria referenciada deve existir;
- leituras do catálogo serão públicas no MVP;
- criação, alteração e movimentação de estoque exigirão autenticação JWT;
- uma saída não pode deixar o estoque negativo;
- alterações de estoque serão transacionais;
- exclusão lógica poderá ser usada para preservar histórico.

## 2. Decisões arquiteturais

A arquitetura principal é deliberadamente única:

```text
GitHub → GitHub Actions → Render Web Service → Supabase PostgreSQL
                         (Docker/Flask)
```

| Camada | Escolha | Situação no PEI 1 |
|---|---|---|
| Linguagem/framework | Python 3.11 + Flask | Definida |
| Servidor WSGI | Gunicorn | Definido |
| Container | Docker | Dockerfile-alvo definido |
| Backend cloud | Render Web Service | Escolhido; deploy futuro |
| Banco cloud | Supabase PostgreSQL | Escolhido; schema futuro |
| Autenticação | JWT na própria API | Planejada |
| Documentação | OpenAPI/Swagger em `/docs` | Planejada |
| CI | GitHub Actions | Pipeline inicial definido |

### Alternativas analisadas

- **Neon:** descartado nesta versão porque o Supabase já é obrigatório em outro projeto da equipe.
- **Dois bancos (Neon + Supabase):** descartado. O catálogo, o preço e o estoque pertencem ao mesmo domínio transacional; separar dados por frequência de alteração adicionaria conexões, migrações, segurança e dificuldade de consistência sem benefício proporcional.
- **Google Cloud Run:** não utilizado. A hospedagem escolhida é o Render, que é uma PaaS independente e não um serviço do Google Cloud.
- **Supabase Auth:** possível evolução. No MVP, a API implementará JWT para manter o escopo e demonstrar autenticação no backend.
- **Redis, WAF, rede privada e domínio próprio:** fora do escopo inicial; poderão ser avaliados em uma evolução paga.

## 3. Arquitetura de execução

Diagrama planejado: [versão HTML](docs/arch/system-design.html). A [imagem exportada](docs/arch/system-design.png) precisa ser reexportada após alterações no template; não representa evidência de deploy.

```text
Cliente / Postman / Frontend
            │ HTTPS (443)
            ▼
┌──────────────────────────────┐
│ Render Web Service            │
│ Container Docker              │
│ Flask + Gunicorn (stateless)  │
└──────────────┬───────────────┘
               │ PostgreSQL com SSL/TLS
               ▼
┌──────────────────────────────┐
│ Supabase PostgreSQL           │
│ Banco relacional gerenciado  │
└──────────────────────────────┘
```

O GitHub armazena o código e o GitHub Actions executa validações. No fluxo principal, o Render constrói a imagem diretamente do Dockerfile; não haverá Artifact Registry ou Docker Hub obrigatório.

### Ambiente local versus cloud

- **Local:** Docker Compose executará a API e um PostgreSQL apenas para desenvolvimento/testes. A conexão local pode usar `sslmode=disable` dentro da rede do Compose.
- **Cloud:** o Render executará somente a API. A persistência de demonstração ficará no Supabase, com `DATABASE_URL` protegida e SSL/TLS conforme a string fornecida pelo Supabase.

## 4. Banco de dados relacional

O Supabase será a fonte única de dados da aplicação. O schema planejado contém:

| Tabela | Campos principais | Regras |
|---|---|---|
| `users` | `id`, `username`, `password_hash`, `role`, `created_at` | usuário e autorização |
| `categories` | `id`, `name`, `created_at` | nome único |
| `products` | `id`, `sku`, `name`, `price`, `category_id`, `active`, timestamps | SKU único, FK de categoria |
| `inventory` | `product_id`, `quantity`, `updated_at` | relação 1:1; quantidade não negativa |
| `stock_movements` | `id`, `product_id`, `type`, `quantity`, `user_id`, `created_at` | histórico opcional do MVP |

A API utilizará SQLAlchemy e migrações para acessar o PostgreSQL. Não será usado acesso direto do cliente ao banco. O pooler do Supabase só será documentado como utilizado se a string de conexão escolhida no painel realmente o configurar.

## 5. Segurança planejada

- credenciais e `JWT_SECRET_KEY` serão variáveis de ambiente no Render;
- `.env` nunca será versionado;
- senhas serão armazenadas com hash, nunca em texto puro;
- JWT usará algoritmo HMAC-SHA256 e expiração definida;
- rotas de escrita exigirão `Authorization: Bearer <token>`;
- entradas serão validadas e consultas parametrizadas/ORM serão usadas;
- o endpoint público utilizará HTTPS fornecido pelo Render;
- a conexão API–Supabase exigirá SSL/TLS conforme a URL do provedor;
- o usuário do banco terá apenas as permissões necessárias, quando configurável no Supabase.

TLS 1.3, AES-256, rate limiting, WAF, mTLS e rede privada não serão afirmados como implementados no PEI 1: dependem do provedor, da configuração e/ou de plano específico. Serão tratados como controles a confirmar ou evolução futura.

## 6. Contrato preliminar da API

As rotas usarão o prefixo uniforme `/api/v1`:

| Método | Rota | Auth | Finalidade |
|---|---|---|---|
| `GET` | `/health` | Não | liveness da aplicação |
| `GET` | `/docs` | Não | documentação OpenAPI/Swagger |
| `POST` | `/api/v1/auth/login` | Não | emitir JWT |
| `GET` | `/api/v1/products` | Não | listar catálogo, com paginação |
| `GET` | `/api/v1/products/<id>` | Não | consultar produto |
| `POST` | `/api/v1/products` | Sim | criar produto e saldo inicial |
| `PUT` | `/api/v1/products/<id>` | Sim | atualizar dados cadastrais |
| `DELETE` | `/api/v1/products/<id>` | Sim | inativar/remover produto |
| `POST` | `/api/v1/products/<id>/stock` | Sim | registrar entrada/saída |

Sucesso e falhas seguirão envelopes previsíveis:

```json
{"data": {"id": 1, "sku": "MOUSE-001"}}
```

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Preço inválido"}}
```

Exemplo de criação:

```json
{"sku":"MOUSE-001","name":"Mouse Gamer","price":149.90,"category_id":1,"quantity":20}
```

## 7. Escalabilidade e operação

O backend será stateless para permitir mais de uma instância caso a plataforma e o plano adotado suportem isso. O volume acadêmico esperado é baixo; portanto, o MVP utilizará uma instância e paginação básica.

- consultas do catálogo justificam índices e paginação;
- atualizações de estoque exigem transações e pool de conexões limitado;
- cold start, suspensão por inatividade, quotas e limites de conexão dependem do plano vigente;
- não será afirmado um limite fixo de concorrência sem configuração e evidência do Render.

Evolução: (1) MVP gratuito; (2) índices, pooling, rate limiting e observabilidade; (3) domínio próprio, backups, alta disponibilidade, rede privada e plano pago.

## 8. CI/CD planejado

Pull requests e pushes em `main` deverão:

1. instalar dependências;
2. executar lint/testes quando os artefatos estiverem implementados;
3. construir a imagem Docker sem mascarar falhas;
4. verificar a inicialização/healthcheck do container;
5. realizar deploy no Render somente após validação e configuração segura.

O PEI 1 entrega o planejamento e um pipeline inicial; os testes completos e o deploy são metas do PEI 2.

## 9. Testes planejados

- unitários: validação de preço/quantidade, senha e JWT;
- integração: `/health`, login, CRUD, transações e estoque;
- fluxo E2E futuro: login → token → criação → consulta → movimentação.

A base de teste deverá usar PostgreSQL/SQLite isolado conforme compatibilidade das migrações; o banco de produção do Supabase não será usado para testes destrutivos.

## 10. Custos e limites

O projeto foi planejado para permanecer nos planos gratuitos durante a demonstração, mas custo zero não é garantia absoluta.

| Componente | Serviço | Risco/limite a acompanhar |
|---|---|---|
| Backend | Render Web Service | suspensão, recursos e quotas do plano |
| Banco | Supabase PostgreSQL | armazenamento, compute, conexões e política do plano |
| Código | GitHub | plano do repositório |
| CI | GitHub Actions | minutos e concorrência |
| Domínio/TLS | subdomínio e HTTPS do Render | domínio customizado fica fora do escopo |

Os limites e preços devem ser consultados nos sites oficiais na data do deploy. Se quotas forem excedidas ou recursos pagos forem ativados, poderá haver cobrança.

## 11. Estado atual e avaliação

### O que já foi feito corretamente

- arquitetura foi reduzida a um fluxo coerente: Render + Docker/Flask + Supabase;
- README diferencia planejamento do PEI 1 de implementação futura;
- alternativas (Neon, Cloud Run, dois bancos e Supabase Auth) estão justificadas;
- domínio, regras iniciais, rotas e controles de segurança foram definidos;
- ambiente local foi separado do ambiente cloud;
- Dockerfile está alinhado à linguagem escolhida e executa como usuário não-root;
- Compose possui rede interna e healthcheck do PostgreSQL;
- scaffold Flask e teste de `/health` são executáveis;
- diagrama representa Render, Supabase, CI/CD e secrets sem expor credenciais.

### O que ainda é protótipo ou precisa de revisão

- `app.py` contém somente `/health`; não é ainda a API de negócio;
- não há modelos SQLAlchemy, migrações, autenticação JWT, CRUD ou Swagger implementados;
- o Dockerfile agora é executável para o scaffold, mas o comando `app:app` deverá ser confirmado quando a estrutura final for definida;
- o CI constrói a imagem e executa testes, mas ainda não possui lint, teste do container ou deploy no Render;
- o Compose ainda contém credenciais locais fixas, aceitáveis apenas para desenvolvimento e que devem ser movidas para um `.env` antes de uso compartilhado;
- o teste atual é somente de saúde; não comprova persistência ou regras de negócio;
- Supabase, Render e limites dos planos ainda precisam ser configurados e comprovados com evidências.

## 12. Evidências planejadas para o PEI 2

- configuração do Render sem valores de secrets;
- projeto/schema no Supabase sem credenciais expostas;
- pipeline aprovado;
- `/health` e `/docs` públicos;
- fluxo login e CRUD demonstrado;
- logs de build/deploy;
- diagrama atualizado.

## 13. Plano atualizado por fases

### Fase A — Encerrar o planejamento do PEI 1

- confirmar integrantes, responsabilidades e branch de trabalho;
- aprovar o contrato das rotas e regras de negócio;
- decidir se `stock_movements` fará parte do MVP;
- registrar no Supabase a região e os limites do plano consultados;
- corrigir o Compose para receber credenciais locais por `.env`;
- manter o diagrama e o README marcados como planejamento até haver evidências.

### Fase B — Implementar a base Flask

- criar configuração por ambiente e extensões SQLAlchemy/Migrate/JWT;
- implementar modelos, constraints e migrações;
- adicionar tratamento padronizado de erros e validação de entrada;
- implementar login, hash de senha e autorização;
- implementar categorias, produtos, inventário e movimentações;
- publicar OpenAPI/Swagger em `/docs`.

### Fase C — Qualidade e container

- criar testes unitários e de integração com banco isolado;
- adicionar lint (por exemplo, Ruff) e cobertura mínima definida pela equipe;
- fazer o CI falhar em lint, teste ou build quebrado;
- testar o container iniciado e o endpoint `/health` em uma etapa real do workflow;
- confirmar o módulo WSGI final e executar como usuário não-root.

### Fase D — Supabase e Render

- criar o projeto PostgreSQL no Supabase;
- aplicar migrações sem usar o banco de produção para testes destrutivos;
- confirmar a string de conexão (direta ou pooler) e `sslmode` suportado;
- criar Web Service Docker no Render;
- configurar `DATABASE_URL` e `JWT_SECRET_KEY` como secrets;
- configurar healthcheck, branch, região e política de deploy;
- testar `/health`, `/docs`, login e CRUD na URL pública.

### Fase E — Evidências e entrega

- coletar prints redigidos do Supabase, Render, CI, Swagger e CRUD;
- atualizar o diagrama para refletir apenas recursos comprovados;
- registrar limites atuais e possível cobrança dos planos;
- revisar o README contra a implementação final;
- registrar decisões e contribuições em commits/pull requests.

## 14. Próximas etapas

1. implementar a aplicação Flask e modelos;
2. criar migrações e schema no Supabase;
3. implementar JWT, CRUD e estoque;
4. finalizar Dockerfile e Compose;
5. adicionar testes e CI rigoroso;
6. criar o Web Service no Render;
7. configurar `DATABASE_URL` e `JWT_SECRET_KEY` como secrets;
8. executar testes públicos e coletar evidências.

## Referências oficiais

- [Render — documentação](https://render.com/docs)
- [Supabase — documentação](https://supabase.com/docs)
- [GitHub Actions — documentação](https://docs.github.com/actions)
- [Flask — documentação](https://flask.palletsprojects.com/)
- [Docker — documentação](https://docs.docker.com/)

## Contribuição e status

Este repositório representa o planejamento do PEI 1. Commits e pull requests devem registrar decisões e dividir responsabilidades entre os quatro integrantes. Funcionalidades ainda não implementadas estão explicitamente marcadas como planejadas.

**Licença:** acadêmico.

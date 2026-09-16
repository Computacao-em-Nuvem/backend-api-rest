# Projeto 3: API REST Híbrida com Containers e Banco de Dados

## Alunos Responsáveis:
- Daniel Marques Carvalho
- Guilherme Brito dos Santos
- Maria Ellen de Jesus Pedreira Santana
- William Costa Correia

## 1. Visão Geral e Diferenciais do Projeto

A aplicação consiste em uma API RESTful de alto desempenho voltada para a gestão unificada de catálogo, precificação e inventário de periféricos e hardware da FSA Hardware & Peripherals. O objetivo central é fornecer um backend conteinerizado, confiável e desacoplado, persistindo dados em um banco relacional gerenciado e operando com custo operacional zero (100% Free Tier).

### Diferenciais Técnicos e Competitivos:
* **Scale-to-Zero e Eficiência de Recursos:** Infraestrutura baseada em containers stateless executados sob demanda, eliminando desperdício computacional em períodos de ociosidade.
* **Connection Pooling Transacional:** Mitigação de sobrecarga de conexões com o banco relacional através de pooler intermediário (PgBouncer), garantindo resiliência em picos de concorrência.
* **Observabilidade e Contratos Vivos:** Inclusão nativa de endpoints de sondagem de integridade (`/health`) e documentação interativa OpenAPI/Swagger acessível no navegador.

A segurança é garantida pelo isolamento estrito de portas, injeção de parâmetros via runtime e tráfego criptografado de ponta a ponta, permitindo escalabilidade horizontal imediata.

## 2. Jornadas de Usuário e Usabilidade

### Jornada do Administrador (CRUD de Produtos e Estoque):
* **Autenticação:** O operador realiza autenticação no endpoint `/auth/login` informando credenciais; a aplicação valida a assinatura criptográfica e retorna um token JWT com claim de expiração.
* **Cadastro de Itens:** O operador envia uma requisição `POST /produtos` com os dados do hardware (SKU, nome, preço, quantidade). O cabeçalho deve carregar o token no padrão `Bearer <token>`.
* **Atualização e Baixa:** Ao receber novos lotes ou registrar vendas, requisições `PUT /produtos/:id` efetuam o reajuste atômico de saldo e preços.
* **Leitura e Consulta:** A vitrine consome `GET /produtos` ou `GET /produtos/:id` para atualizar a listagem de componentes em tempo real.

### Experiência do Desenvolvedor (DX):
* **Respostas Padronizadas:** Respostas em JSON encapsuladas em padrões previsíveis (`{"data": ...}` para sucesso e `{"error": {"code": ..., "message": ...}}` para falhas).
* **Semântica de Erros:** Adoção estrita de códigos HTTP (200, 201, 204, 400, 401, 403, 404, 500).
* **Documentação Auto-gerada:** Documentação interativa em `/docs` permitindo a execução de testes de endpoints direto pelo navegador.

## 3. System Design e Arquitetura Cloud

A topologia equilibra serviços gerenciados para garantir disponibilidade contínua sem custos.

![System Design](docs/system-design.png)

### Recursos Cloud Utilizados:
* **Compute (PaaS / Containers):** Render Web Services ou Google Cloud Run para hospedagem do container Docker stateless.
* **Database (DBaaS Serverless):** Neon ou Supabase (PostgreSQL gerenciado com PgBouncer integrado).
* **Borda e Proxy:** Load Balancer nativo da PaaS com terminação TLS/HTTPS automática.
* **CI/CD:** GitHub Actions com integração direta de secrets.

### Topologia de Rede e Borda:
* O tráfego externo de clientes (Postman, Frontend, Web) atinge a borda na porta padrão 443 (HTTPS) com certificados TLS renovados automaticamente.
* O proxy reverso da PaaS encarrega-se de encaminhar a requisição internamente para a porta dinâmica atribuída ao container (`$PORT`).

### Conectividade e Conexões com Banco de Dados:
* A aplicação Flask se conecta ao banco relacional via protocolo TCP seguro forçado (`sslmode=require`).
* A conexão é intermediada pela porta do PgBouncer (6543) operando em modo Transaction Pooling, evitando esgotamento de threads no banco de dados principal. Conexões administrativas diretas (porta 5432) ficam bloqueadas para a aplicação.

### Segurança de Borda e DNS:
* Mitigação de ataques comuns (injeção, payloads abusivos) tratada via middlewares no Flask e limitação de taxa (rate limiting).
* O roteamento DNS ocorre por meio de subdomínios automáticos com terminação SSL da PaaS (ex: `api-hardware.onrender.com`).

## 4. Segurança e Gestão de Acessos

* **Princípio do Menor Privilégio:** O usuário configurado na string de conexão do banco de dados possui permissões restritas apenas às tabelas do schema de negócio (SELECT, INSERT, UPDATE, DELETE), sem permissões de superusuário (SUPERUSER / ALTER DATABASE).
* **Injeção Dinâmica de Segredos:** Nenhuma credencial trafega via código. Variáveis sensíveis (`DATABASE_URL`, `JWT_SECRET_KEY`) são injetadas estritamente em tempo de execução através do painel de variáveis de ambiente seguras da PaaS e dos secrets do repositório.
* **Dados em Trânsito e em Repouso:** Todo tráfego cliente-API e API-DB trafega sobre TLS 1.3 criptografado. O armazenamento persistente do banco serverless conta com criptografia em repouso AES-256 habilitada por padrão pelo provedor.

## 5. Plano de Escalonamento (Auto Scaling)

* **Scale-to-Zero & Cold Starts:** Em períodos sem tráfego, os contêineres entram em repouso absoluto, zerando o consumo de horas computacionais. A inicialização a frio (cold start) é minimizada pelo uso de imagens Docker enxutas (Python Alpine/Slim).
* **Escalonamento Horizontal e Métricas:** Em plataformas PaaS e Serverless Containers (Google Cloud Run e Render), o escalonamento horizontal é ativado primariamente pela saturação da concorrência de requisições simultâneas em trânsito (por exemplo, ao ultrapassar o threshold configurado de 80 conexões simultâneas por container), provisionando novas réplicas antes que ocorra sobrecarga direta de CPU ou memória.
* **Resiliência via Connection Pooling:** A proliferação de réplicas de containers não satura o PostgreSQL, pois todas as requisições canalizam-se através da camada intermediária de pooling transacional (PgBouncer).

## 6. Estrutura de Banco de Dados (SQLAlchemy)

O esquema relacional é estruturado em integridade referencial estrita, contemplando relacionamento de 1:N entre Categorias e Produtos, e relacionamento 1:1 entre Produtos e Inventário.

### Dicionário de Dados:

| Tabela | Coluna | Tipo | Constraints | Descrição |

| `categories` | `id` | INTEGER | PK, Auto Increment | Identificador único da categoria |

| `categories` | `name` | VARCHAR(100) | NOT NULL, UNIQUE | Nome da categoria (ex: Hardware) |

| `products` | `id` | INTEGER | PK, Auto Increment | Identificador primário do item |

| `products` | `sku` | VARCHAR(64) | NOT NULL, UNIQUE | Código de controle de estoque |

| `products` | `name` | VARCHAR(255) | NOT NULL | Nome comercial do produto |

| `products` | `price` | NUMERIC(10,2) | NOT NULL | Preço unitário de venda |

| `products` | `category_id` | INTEGER | FK -> categories.id | Vínculo relacional com categoria |

| `inventory` | `product_id` | INTEGER | PK, FK -> products.id | Chave estrangeira e primária (1:1) |

| `inventory` | `quantity` | INTEGER | NOT NULL, DEFAULT 0 | Saldo em unidades físicas |

### Mapeamento SQLAlchemy (Trecho Técnico):

```python
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(255), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), nullable=False)
    
    inventory = db.relationship('Inventory', backref='product', uselist=False, cascade="all, delete-orphan")

class Inventory(db.Model):
    __tablename__ = 'inventory'
    product_id = db.Column(db.Integer, db.ForeignKey('products.id', ondelete="CASCADE"), primary_key=True)
    quantity = db.Column(db.Integer, nullable=False, default=0)
```

# 7. Design de Software (UML Descritivo)

### Diagrama de Classes:

* **Product:**
  * **Atributos:** `id: Integer`, `sku: String`, `name: String`, `price: Decimal`, `category_id: Integer`.
  * **Métodos:** `to_dict()`, `update_details(name, price)`.
* **Inventory:**
  * **Atributos:** `product_id: Integer`, `quantity: Integer`.
  * **Métodos:** `update_stock(quantity)`, `has_stock(): Boolean`.
* **User (Auth):**
  * **Atributos:** `id: Integer`, `username: String`, `password_hash: String`.
  * **Métodos:** `set_password(pwd)`, `check_password(pwd): Boolean`.

### Diagrama de Sequência 1: Autenticação de Usuário (Login):
1. Cliente -> Rota (`POST /api/v1/auth/login`) enviando credenciais.
2. Rota -> `AuthController`: repassa JSON recebido.
3. `AuthController` -> `UserModel`: busca registro por username.
4. `UserModel` -> Banco de Dados: executa SELECT.
5. Banco de Dados -> `UserModel`: retorna tupla de dados.
6. `AuthController`: executa verificação de hash com bcrypt; se válido, assina token JWT com claim de expiração.
7. `AuthController` -> Cliente: retorna HTTP 200 OK com `{"access_token": "<token>"}`.

### Diagrama de Sequência 2: Cadastro de Produto e Estoque:
1. Cliente -> Rota (`POST /api/v1/produtos`) enviando payload e token JWT no header.
2. Rota: interceptador valida assinatura do JWT.
3. Rota -> `ProductController`: entrega dados deserializados.
4. `ProductController` -> `ProductModel` & `InventoryModel`: instancia entidades associadas.
5. `ProductModel` -> SQLAlchemy: anexa entidades na sessão (`db.session.add`).
6. SQLAlchemy -> Banco de Dados: dispara transação atômica (COMMIT).
7. `ProductController` -> Cliente: responde HTTP 201 Created com os dados do produto registrado.

# 8. Design e Documentação da API REST

* **Versionamento:** Prefixo unificado `/api/v1/`.
* **Autenticação:** Baseada em JSON Web Tokens (PyJWT / Flask-JWT-Extended) com algoritmo HMAC-SHA256, tempo de vida de 1 hora e transporte via header `Authorization: Bearer <token>`.

### Mapeamento de Rotas:

| Método | Rota | Protegida? | Descrição | Status HTTP |

| `GET` | `/health` | Não | Sonda de Liveness e integridade da aplicação | 200 OK |

| `GET` | `/docs` | Não | Documentação interativa OpenAPI/Swagger | 200 OK |

| `POST` | `/api/v1/auth/login` | Não | Autenticação e emissão de token JWT | 200 OK / 401 Unauthorized |

| `GET` | `/api/v1/produtos` | Não | Listagem paginada do catálogo | 200 OK |

| `GET` | `/api/v1/produtos/:id` | Não | Detalhes de um item por ID | 200 OK / 404 Not Found |

| `POST` | `/api/v1/produtos` | Sim | Criação de produto com saldo inicial | 201 Created / 400 Bad Request |

| `PUT` | `/api/v1/produtos/:id` | Sim | Atualização cadastral e de estoque | 200 OK / 404 Not Found |

| `DELETE` | `/api/v1/produtos/:id` | Sim | Remoção lógica ou física do produto | 204 No Content / 404 Not Found |

### Swagger/OpenAPI:
Configuração implementada via `flask-smorest` ou `flasgger`, expondo documentação interativa em `/docs` gerada a partir dos schemas de validação da aplicação.

# 9. Estratégia de Testes (Quality Assurance)

* **Testes Unitários:** Executados com `pytest`, cobrindo isoladamente a validação de regras de cálculo de preço, formatação de dados e mecanismos de verificação e hashing de senhas, utilizando mocks para dependências externas.
* **Testes de Integração:** Emprego de fixture `app.test_client()` do Flask apontando para uma base de testes local em SQLite em memória (`sqlite:///:memory:`). Valida a resposta das rotas, persistência relacional e transações atômicas de escrita.
* **Testes End-to-End (E2E):** Suite automatizada rodando no GitHub Actions que executa requisições HTTP reais contra o endpoint público de teste da PaaS para validar o ciclo completo (login -> obtenção do token -> inclusão de item -> conferência no inventário).

# 10. DevOps, CI/CD e Infraestrutura

### Dockerfile Multi-Stage:

# Stage 1: Build
```dockerfile
FROM python:3.11-slim as builder
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt
```

# Stage 2: Runtime
```dockerfile
FROM python:3.11-slim as runner
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 && rm -rf /var/lib/apt/lists/*
COPY --from=builder /root/.local /root/.local
COPY . .
ENV PATH=/root/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1
EXPOSE 5000
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-5000} app:app"]
```

### Automação via GitHub Actions:
Workflow disparado a cada push na branch `main`:
1. Executa linter (`flake8`) e bateria de testes (`pytest`).
2. Constrói e valida a integridade do container Docker.  
3. Aciona o webhook autenticado de auto-deploy na plataforma PaaS escolhida (Render / Cloud Run).  

### Gestão de Segredos:
Chaves de autenticação de deploy e strings de conexão são declaradas exclusivamente no GitHub Secrets, garantindo que nenhum dado confidencial permaneça versionado no Git.

# 11. Detalhamento de Custos

Análise orçamentária demonstrando a conformidade estrita com a restrição de custo zero solicitada no projeto:  

| Componente | Provedor / Serviço | Modalidade de Cobrança | Custo Mensal Estimado |

| Runtime do Container | Render / Google Cloud Run | Free Tier (Instância Web com scale-to-zero) | US$ 0,00 |

| Banco de Dados Relacional | Neon DB / Supabase | Free Tier (PostgreSQL Serverless persistente) | US$ 0,00 |

| Connection Pooler | PgBouncer Gerenciado (Nativo do BD) | Incluso no plano gratuito | US$ 0,00 |

| Terminação TLS / Borda | Proxy Reverso Nativo da PaaS | Incluso no plano gratuito | US$ 0,00 |

| Integração Contínua (CI/CD) | GitHub Actions | 2.000 min/mês em repositórios públicos | US$ 0,00 |

| Registro e Transferência | Deploy via Git / OCI Build Nativo | Incluso no free tier da plataforma | US$ 0,00 |

| **Custo Mensal Total** | **Ambiente Operacional Completo** | **Isento de cobranças** | **US$ 0,00** |

# Evidências de Deploy e Validação (PEI 2)

Adicionar nesta pasta as capturas de tela após configurar o **Supabase**, o **Render Web Service** e executar o pipeline no **GitHub Actions**. Colocar os nomes igual aos referenciados no [README principal](../../README.md):

| Arquivo esperado | O que comprova | Cuidados de segurança |
|---|---|---|
| `01-render-web-service-live.png` | Painel do **Render Web Service** com status *Live*, runtime *Docker*, plano *Free* e URL pública `https://<servico>.onrender.com` | Nenhum segredo exposto |
| `02-render-env-vars-redacted.png` | Tela *Environment* do Render mostrando `DATABASE_URL`, `JWT_SECRET_KEY`, `SECRET_KEY`, `FLASK_ENV` e `RUN_MIGRATIONS` configuradas | **Ocultar/redigir** os valores reais antes de salvar |
| `03-supabase-tables.png` | *Table Editor* ou *Schema Visualizer* do **Supabase PostgreSQL** exibindo as 5 tabelas (`users`, `categories`, `products`, `inventory`, `stock_movements`) | Não exibir connection string ou senhas |
| `04-github-actions-green.png` | Execução aprovada do workflow **CI** no GitHub Actions (`Ruff`, `Pytest + Coverage`, `Docker Build` e `Smoke Test`) | — |
| `05-swagger-ui-crud.png` | Swagger UI público em `/docs/` e demonstração do fluxo autenticado (login JWT + CRUD + movimentação de estoque `IN`/`OUT`) | — |

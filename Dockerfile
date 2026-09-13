# Stage 1: Build & Dependências
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci

# Stage 2: Imagem Final de Produção (Stateless e Leve)
FROM node:20-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production
# Porta padrão dinamicamente sobrescrita pela PaaS em runtime
ENV PORT=8000

COPY --from=builder /app/node_modules ./node_modules
COPY . .

# Execução como usuário não-root (Boas práticas de segurança)
USER node

EXPOSE 8000

CMD ["node", "src/index.js"]
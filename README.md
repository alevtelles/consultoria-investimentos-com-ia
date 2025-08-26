# Backend - Sistema de Consultoria de Investimentos com IA

Sistema backend desenvolvido em FastAPI para fornecer consultoria personalizada de investimentos usando inteligência artificial.

## 🚀 Tecnologias

- **Framework:** FastAPI 0.104.1
- **Python:** 3.11+
- **Banco de Dados:** PostgreSQL
- **ORM:** SQLAlchemy 2.0
- **Autenticação:** JWT (python-jose)
- **IA:** LangChain + OpenAI
- **Servidor:** Uvicorn
- **Containerização:** Docker

## 📋 Pré-requisitos

- Python 3.11 ou superior
- PostgreSQL 14+
- Docker e Docker Compose (opcional)
- OpenAI API Key

## 🔧 Instalação

### 1. Clone o repositório

```bash
git clone <url-do-repositorio>
cd backend
```

### 2. Configure as variáveis de ambiente

```bash
cp .env.example .env
```

Edite o arquivo `.env` com suas configurações:

```env
# Database
DATABASE_URL=postgresql://user:password@localhost/dbname

# Security
SECRET_KEY=your-secret-key-here
JWT_SECRET_KEY=your-jwt-secret-key

# OpenAI
OPENAI_API_KEY=your-openai-api-key

# Application
ENVIRONMENT=development
DEBUG=true
```

### 3. Instale as dependências

```bash
# Criar ambiente virtual
python -m venv venv

# Ativar ambiente virtual
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# Instalar dependências
pip install -r requirements.txt
```

### 4. Configure o banco de dados

```bash
# Criar banco de dados
createdb agente_investimentos

# Executar migrações
alembic upgrade head
```

## 🐳 Docker

### Construir e executar com Docker

```bash
# Construir imagem
make docker-build

# Executar container
make docker-run

# Ou usar docker-compose
docker-compose up -d
```

## 🏃‍♂️ Executando o Projeto

### Desenvolvimento

```bash
# Modo desenvolvimento com reload automático
make dev

# Ou diretamente
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Produção

```bash
# Executar em produção
make run

# Ou com gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
```

## 📁 Estrutura do Projeto

```
backend/
├── app/
│   ├── api/              # Endpoints da API
│   │   ├── endpoints/    # Rotas organizadas por domínio
│   │   └── deps/         # Dependências compartilhadas
│   ├── core/             # Configurações centrais
│   │   ├── config.py     # Configurações da aplicação
│   │   ├── database.py   # Configuração do banco
│   │   └── security.py   # Utilitários de segurança
│   ├── models/           # Modelos de dados
│   │   ├── schemas.py    # Schemas Pydantic
│   │   └── user.py       # Modelo SQLAlchemy
│   └── services/         # Lógica de negócio
│       ├── auth_service.py      # Serviço de autenticação
│       ├── investment_agent.py  # Agente de IA
│       └── jwt_service.py        # Gerenciamento JWT
├── tests/                # Testes automatizados
│   ├── unit/            # Testes unitários
│   ├── integration/     # Testes de integração
│   └── security/        # Testes de segurança
├── alembic/             # Migrações do banco
├── scripts/             # Scripts utilitários
├── main.py              # Ponto de entrada
└── requirements.txt     # Dependências
```

## 🔑 API Endpoints

### Autenticação

- `POST /auth/register` - Registrar novo usuário
- `POST /auth/login` - Login de usuário
- `POST /auth/refresh` - Renovar token de acesso
- `GET /auth/me` - Obter dados do usuário atual
- `POST /auth/change-password` - Alterar senha
- `POST /auth/logout` - Logout

### Usuários

- `POST /users/` - Criar usuário (admin)
- `GET /users/{id}` - Obter dados do usuário
- `PUT /users/{id}` - Atualizar usuário
- `DELETE /users/{id}` - Deletar usuário (soft delete)

### Agente de Investimentos

- `POST /agente/consulta` - Obter consultoria personalizada de investimentos

### Sistema

- `GET /` - Health check
- `GET /health` - Status do banco de dados
- `GET /docs` - Documentação Swagger
- `GET /redoc` - Documentação ReDoc

## 🧪 Testes

### Executar todos os testes

```bash
make test
```

### Testes com cobertura

```bash
make test-coverage
```

### Testes específicos

```bash
# Testes unitários
make test-unit

# Testes de integração
make test-integration

# Testes de segurança
make test-security
```

## 🛠️ Comandos Úteis (Makefile)

```bash
# Desenvolvimento
make dev              # Executar em modo desenvolvimento
make install          # Instalar dependências
make clean           # Limpar arquivos temporários

# Banco de Dados
make db-upgrade      # Aplicar migrações
make db-downgrade    # Reverter última migração
make db-reset        # Resetar banco de dados
make db-seed         # Popular banco com dados de teste

# Qualidade de Código
make lint            # Executar linters
make format          # Formatar código
make type-check      # Verificar tipos

# Docker
make docker-build    # Construir imagem
make docker-run      # Executar container
make docker-stop     # Parar container
make docker-logs     # Ver logs do container

# Testes
make test            # Executar todos os testes
make test-coverage   # Testes com relatório de cobertura
make test-watch      # Testes em modo watch
```

## 🔒 Segurança

### Funcionalidades de Segurança

- **Autenticação JWT** com tokens de acesso e refresh
- **Hashing de senhas** com bcrypt
- **Validação de dados** com Pydantic
- **Rate limiting** para prevenção de ataques
- **CORS** configurado para domínios específicos
- **SQL Injection Protection** via SQLAlchemy ORM
- **Validação de entrada** em todos os endpoints

### Boas Práticas

1. Nunca commite arquivos `.env` ou credenciais
2. Use senhas fortes para o banco de dados
3. Mantenha as dependências atualizadas
4. Execute testes de segurança regularmente
5. Configure HTTPS em produção
6. Implemente logs de auditoria

## 📊 Modelos de Dados

### User Model

```python
{
    "id": "uuid",
    "email": "string",
    "name": "string",
    "phone": "string",
    "monthly_income": "decimal",
    "current_assets": "decimal",
    "investment_amount": "decimal",
    "risk_profile": "enum",
    "investment_objectives": "array",
    "investment_timeline": "string",
    "has_investments": "boolean",
    "investment_types": "array",
    "investment_knowledge": "string",
    "created_at": "datetime",
    "updated_at": "datetime",
    "is_active": "boolean"
}
```

### Perfis de Risco

- `CONSERVATIVE` - Conservador
- `MODERATE` - Moderado
- `AGGRESSIVE` - Agressivo

### Objetivos de Investimento

- `EMERGENCY_FUND` - Reserva de emergência
- `RETIREMENT` - Aposentadoria
- `PROPERTY_PURCHASE` - Compra de imóvel
- `EDUCATION` - Educação
- `EXTRA_INCOME` - Renda extra
- `WEALTH_GROWTH` - Crescimento de patrimônio

## 🤖 Agente de IA

O sistema utiliza um agente inteligente baseado em LangChain que analisa o perfil do investidor e fornece recomendações personalizadas considerando:

- Perfil de risco do investidor
- Objetivos financeiros
- Horizonte de investimento
- Conhecimento prévio
- Situação financeira atual

### Personas do Agente

1. **Analista Financeiro** - Análise técnica e fundamentalista
2. **Estrategista de Investimentos** - Planejamento e diversificação
3. **Educador Financeiro** - Explicações didáticas e educação

## 📝 Migrações de Banco de Dados

### Criar nova migração

```bash
alembic revision --autogenerate -m "descrição da mudança"
```

### Aplicar migrações

```bash
alembic upgrade head
```

### Reverter migração

```bash
alembic downgrade -1
```

## 🐛 Troubleshooting

### Erro de conexão com PostgreSQL

```bash
# Verificar se PostgreSQL está rodando
sudo systemctl status postgresql

# Verificar conexão
psql -U usuario -d database -h localhost
```

### Erro de dependências

```bash
# Limpar cache e reinstalar
pip cache purge
pip install -r requirements.txt --force-reinstall
```

### Erro de migração

```bash
# Resetar banco e reaplicar migrações
make db-reset
alembic upgrade head
```

## 📄 Licença

Este projeto é para fins educacionais e demonstração.

## 👥 Contribuindo

1. Fork o projeto
2. Crie sua feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

## 📞 Suporte

Para questões e suporte, abra uma issue no GitHub.

---
Desenvolvido com ❤️ para educação financeira e demonstração tecnológica
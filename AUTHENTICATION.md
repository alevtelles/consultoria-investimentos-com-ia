# Sistema de Autenticação JWT

## Visão Geral

Este sistema implementa autenticação JWT (JSON Web Tokens) completa para a API do Agente de Investimentos, seguindo as melhores práticas de segurança do FastAPI.

## Funcionalidades Implementadas

### 1. Registro de Usuários
- **Endpoint**: `POST /auth/register`
- **Validações**: Email único, senha forte (6+ chars, maiúscula, minúscula, número)
- **Retorna**: Tokens de acesso e refresh para login automático

### 2. Login
- **Endpoint**: `POST /auth/login`
- **Autenticação**: Email e senha
- **Retorna**: Access token (30 min) e refresh token (7 dias)

### 3. Refresh Token
- **Endpoint**: `POST /auth/refresh`
- **Função**: Renovar access token usando refresh token válido

### 4. Perfil do Usuário
- **Endpoint**: `GET /auth/me`
- **Autenticação**: Requer Bearer token
- **Retorna**: Dados do usuário atual

### 5. Alteração de Senha
- **Endpoint**: `POST /auth/change-password`
- **Validações**: Senha atual correta, nova senha forte

### 6. Logout
- **Endpoint**: `POST /auth/logout`
- **Função**: Validar token (implementação básica)

## Segurança Implementada

### Hash de Senhas
- **Algoritmo**: bcrypt com salt automático
- **Função**: `passlib.context.CryptContext`

### JWT Tokens
- **Algoritmo**: HS256
- **Access Token**: 30 minutos de validade
- **Refresh Token**: 7 dias de validade
- **Claims**: sub (user_id), email, type, exp

### Validações de Senha
- Mínimo 6 caracteres
- Pelo menos 1 letra maiúscula
- Pelo menos 1 letra minúscula  
- Pelo menos 1 número

## Endpoints Protegidos

Todos os endpoints abaixo requerem header `Authorization: Bearer <access_token>`:

- `GET /users/{user_id}` - Ver perfil (apenas próprio)
- `PUT /users/{user_id}` - Atualizar perfil (apenas próprio)
- `DELETE /users/{user_id}` - Desativar conta (apenas própria)
- `POST /agente/consulta` - Consultar agente IA
- `GET /auth/me` - Dados do usuário atual
- `POST /auth/change-password` - Alterar senha

## Como Usar

### 1. Registro
```http
POST /auth/register
Content-Type: application/json

{
    "nome": "João Silva",
    "email": "joao@email.com",
    "password": "MinhaSenh@123",
    "telefone": "(11) 99999-9999"
}
```

### 2. Login
```http
POST /auth/login
Content-Type: application/json

{
    "email": "joao@email.com",
    "password": "MinhaSenh@123"
}
```

### 3. Usar Access Token
```http
GET /auth/me
Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...
```

### 4. Renovar Token
```http
POST /auth/refresh
Content-Type: application/json

{
    "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
}
```

## Configuração

### Variáveis de Ambiente
```bash
# .env
SECRET_KEY=sua-chave-secreta-forte-32-caracteres-ou-mais
DATABASE_URL=postgresql://user:pass@localhost:5432/db
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

### Dependências Instaladas
```
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.6
```

## Estrutura do Código

```
app/
├── core/
│   ├── config.py          # Configurações JWT e app
│   └── security.py        # Hash senhas e JWT utils
├── models/
│   ├── user.py           # Model User com senha_hash
│   └── auth_schemas.py   # Schemas autenticação
├── services/
│   ├── auth_service.py   # Lógica de negócio auth
│   └── jwt_service.py    # Abstração JWT
├── api/
│   ├── deps/
│   │   └── auth.py       # Dependências FastAPI
│   └── endpoints/
│       └── auth.py       # Endpoints autenticação
└── main.py              # App principal com rotas
```

## Database Migration

Execute a migração para adicionar o campo senha:

```bash
cd backend
alembic upgrade head
```

## Testes de Autenticação

Use o Swagger UI em `/docs` para testar todos os endpoints ou use curl/Postman com os exemplos acima.

## Próximas Implementações

- [ ] Sistema de roles/permissions
- [ ] Reset de senha por email
- [ ] Blacklist de tokens para logout real
- [ ] Rate limiting para login
- [ ] 2FA (autenticação de dois fatores)
- [ ] OAuth2 com Google/GitHub
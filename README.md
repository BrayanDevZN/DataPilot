<div align="center">

<a href="https://github.com/BrayanDevZN/DataPilot">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="script/interface/public/datapilot-logo-light.svg">
    <img src="script/interface/public/datapilot-logo-dark.svg" alt="DataPilot AI" width="460">
  </picture>
</a>

### Envie seus dados. Converse com eles. Receba dashboards prontos.

Plataforma de análise de dados com **agentes de IA** que planejam os gráficos, **calculam os números de forma determinística** e explicam o resultado em linguagem natural, tudo podendo rodar 100% local.

[![Server tests](https://github.com/BrayanDevZN/DataPilot/actions/workflows/server.yaml/badge.svg)](https://github.com/BrayanDevZN/DataPilot/actions/workflows/server.yaml)

<sub>**Backend**</sub><br>
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00?logo=sqlalchemy&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)

<sub>**IA e dados**</sub><br>
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?logo=langchain&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![OpenAI API](https://img.shields.io/badge/API_compat%C3%ADvel-OpenAI-412991?logo=openai&logoColor=white)
![Polars](https://img.shields.io/badge/Polars-CD792C?logo=polars&logoColor=white)
![Apache Spark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)

<sub>**Persistência**</sub><br>
![Redis](https://img.shields.io/badge/Redis-FF4438?logo=redis&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

<sub>**Frontend**</sub><br>
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)
![shadcn/ui](https://img.shields.io/badge/shadcn%2Fui-000000?logo=shadcnui&logoColor=white)

<sub>**Infra**</sub><br>
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

[Funcionalidades](#funcionalidades) · [Arquitetura](#arquitetura) · [Como funciona](#como-funciona-em-detalhe) · [API](#referência-rápida-da-api) · [Como rodar](#como-rodar) · [Testes](#testes-e-ci)

</div>

---

## Sumário

- [O que é](#o-que-é)
- [Funcionalidades](#funcionalidades)
- [Tecnologias](#tecnologias)
- [Arquitetura](#arquitetura)
- [Como funciona, em detalhe](#como-funciona-em-detalhe)
  - [Ciclo de vida do backend](#ciclo-de-vida-do-backend)
  - [Autenticação e sessão](#autenticação-e-sessão)
  - [Ingestão de arquivos](#ingestão-de-arquivos)
  - [Os agentes de IA](#os-agentes-de-ia)
  - [Geração de dashboards](#geração-de-dashboards)
  - [Chat com os dados](#chat-com-os-dados)
  - [Colaboração e links de compartilhamento](#colaboração-e-links-de-compartilhamento)
  - [Painel administrativo](#painel-administrativo)
  - [Persistência e cache](#persistência-e-cache)
  - [Rate limit](#rate-limit)
  - [Frontend](#frontend)
- [Referência rápida da API](#referência-rápida-da-api)
- [Modelo de dados](#modelo-de-dados)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Como rodar](#como-rodar)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Testes e CI](#testes-e-ci)
- [Limitações conhecidas](#limitações-conhecidas)

---

## O que é

O DataPilot recebe um arquivo de dados (CSV, JSON, Excel ou Parquet) e usa um conjunto de agentes de IA para:

1. **Entender** a estrutura do dataset (colunas, tipos, estatísticas);
2. **Planejar** quais gráficos fazem sentido para o pedido do usuário;
3. **Calcular** os dados desses gráficos de forma determinística (Polars ou Spark), sem o modelo "inventar" números;
4. **Explicar** o resultado em linguagem natural e permitir perguntas de acompanhamento em um chat.

O modelo de linguagem é **qualquer servidor compatível com a API da OpenAI** (por padrão, um [LM Studio](https://lmstudio.ai/) local), então nenhum dado precisa sair da sua máquina.

## Funcionalidades

- Login por e-mail e senha, com **verificação em duas etapas por e-mail** e **login com Google**.
- *Fontes de dados* por **arquivo** (CSV, JSON, Excel, Parquet) ou por **consulta SQL somente leitura** em um PostgreSQL externo, com atualização agendada.
- **Dashboards gerados por IA** a partir de um prompt, com gráficos interativos (drill-down, ajustes de aparência, exportação em PDF/imagem).
- **Chat com os dados** (e chat geral), com **imagens** anexadas e **áudio** transcrito no navegador.
- **Colaboração**: convide pessoas por nome de usuário ou gere **links de compartilhamento** com permissão e validade.
- **Notificações** de colaboração.
- **Painel admin** com estatísticas, gestão de usuários (banir, mudar cargo, excluir) e avisos.
- Rate limit por usuário/IP e global.

## Tecnologias

| Camada | Tecnologia | Para que serve |
|---|---|---|
| API | **FastAPI** + **Uvicorn** (uvloop) | Rotas REST assíncronas, documentação automática em `/docs` |
| Validação | **Pydantic v2** | Schemas de entrada e saída |
| IA | **LangChain**, **LangGraph**, `langchain-openai` | Agentes, ferramentas (tool calling) e orquestração |
| Modelo | API compatível com OpenAI (LM Studio, OpenAI etc.) | Geração de texto, planos e visão (imagens) |
| Dados | **Polars** + **fastexcel** | Leitura e cálculo para datasets pequenos/médios |
| Dados (grandes) | **PySpark** | Cálculo para datasets acima do limiar (100 mil linhas por padrão) |
| Banco | **SQLAlchemy 2** async + **aiosqlite** / **asyncpg** | SQLite local por padrão, PostgreSQL em produção |
| Cache | **Redis** (ou **diskcache** local) | Códigos de verificação, contexto de dashboards, rate limit, sessões |
| Auth | **PyJWT**, **bcrypt**, Google Identity Services (via `httpx`) | Tokens, hash de senha, login social |
| E-mail | **yagmail** (Gmail) + templates HTML (**premailer**) | Códigos de verificação e avisos |
| Frontend | **React 19**, **TypeScript**, **Vite**, **react-router** | SPA |
| UI | **Tailwind CSS 4**, **shadcn/ui** (Radix), **motion**, **sonner**, **lucide-react** | Componentes, animações e toasts |
| Gráficos | **Recharts**, **html2canvas**, **jsPDF**, **react-markdown** | Visualização, exportação e renderização de respostas |
| Infra | **Docker**, **Docker Compose**, **Nginx** | Empacotamento e servir o front |
| CI | **GitHub Actions** | Testes unitários, de integração e funcionais |

## Arquitetura

```mermaid
flowchart LR
    U[Navegador<br/>React + TS] -- cookies httpOnly --> N[Nginx :5173]
    N --> F[(SPA estática)]
    U -- REST/JSON --> A[FastAPI :8000]

    subgraph Backend
      A --> M[Middleware<br/>rate limit]
      M --> H[Handles<br/>rotas]
      H --> AG[AgentManager]
      H --> R[Repository<br/>Aside]
      H --> S[Sender<br/>e-mail]
      H --> O[Google OAuth]
    end

    AG -- API OpenAI --> LLM[(LM Studio / OpenAI)]
    AG --> T[Ferramentas de dados<br/>Polars / Spark]
    R --> DB[(SQLite / PostgreSQL)]
    R --> C[(Redis / disco)]
    M --> C
```

O backend é dividido em camadas com responsabilidades bem separadas:

| Camada | Pasta | Responsabilidade |
|---|---|---|
| Handles | `handles/` | Rotas FastAPI; lêem os objetos de `app.state` por dependências (`CurrentUser`, `AsideDep`, `AgentsDep`...) |
| Schema | `schema/` | Modelos Pydantic de entrada/saída |
| Agents | `agents/` | Agentes de IA, prompts e ferramentas de dados. **Não conhece banco, usuário nem cache** |
| Repository | `repository/` | Modelos SQLAlchemy, operações de banco, cache e o `Aside` (banco + cache juntos) |
| Auth / Session | `auth/`, `session.py` | JWT, hash de senha, cookies |
| Ingestion | `ingestion/` | Leitura dos arquivos enviados |
| Sender | `sender/` | Envio de e-mails e templates |
| OAuth | `oauth/` | Validação do token do Google |

## Como funciona, em detalhe

### Ciclo de vida do backend

`main.py` monta o `FastAPI`, registra os roteadores, o tratamento de exceções, o middleware de rate limit e o CORS (com credenciais, restrito a `ORIGIN`).

No `lifespan` (`lifespan.py`) as variáveis de ambiente são carregadas (obrigatórias falham cedo com `EnvNotFoundError`) e os serviços são criados e guardados em `app.state`: `sender`, `jwt`, `hash`, `google`, `agent`, `templates`, `database` e `sessions`. Ao desligar, os clientes HTTP dos agentes são fechados.

### Autenticação e sessão

- A sessão usa **cookies httpOnly** (token de acesso + refresh), nunca expostos ao JavaScript. O frontend pergunta `GET /users/` ao abrir para saber se há sessão e renova com `/auth/refresh` ao receber um 401.
- Senhas são guardadas com **bcrypt**; tokens são **JWT** assinados com `JWT_SECRET`.
- **2FA por e-mail**: no login, se o usuário tem a verificação ativa, o servidor devolve `202` e envia um código de 6 dígitos. O código vive no cache com validade curta (60 s), chave `{tipo}:{email}`, e é consumido uma única vez. O código **nunca** aparece na resposta da API.
- **Cadastro e recuperação de senha** também passam por código enviado por e-mail.
- **Login com Google**: o front envia o ID token do Google Identity Services para `POST /auth/google`. O backend o valida (audiência, emissor, e-mail verificado), reaproveita a conta que tenha o mesmo e-mail ou cria uma nova (foto do Google vira foto de perfil). O login com Google pula o 2FA. Quem criou conta pelo Google pode definir uma senha pelo fluxo "esqueci minha senha".
- Contas **banidas** são bloqueadas em login, refresh e em qualquer requisição (`403 Account banned`).

### Ingestão de arquivos

`ingestion/read.py` (`FileReader`) lê **CSV, JSON, Excel e Parquet** com Polars. Arquivos inválidos geram `IngestionError`, devolvido como `400`. O upload acontece em `POST/PATCH /data-sources/file` e também diretamente ao gerar um dashboard.

**Fonte SQL** (`/data-sources/sql`): `ingestion/query.py` (`SQLQueryTool`) conecta num PostgreSQL externo (`postgresql+asyncpg://...`) e executa **uma única consulta `SELECT`**. A consulta é analisada com **sqlglot**, e qualquer `INSERT/UPDATE/DELETE/DROP/...` é recusado. A execução roda em transação `READ ONLY`, com timeout de 15 s de conexão/consulta e limite de 50 mil linhas. O resultado vira um *snapshot* guardado na fonte e pode ser atualizado em intervalo de dias (`refresh_interval_days`).

### Os agentes de IA

O `AgentManager` (`agents/manage.py`) orquestra vários agentes especializados, cada um com um prompt em Markdown (`agents/prompts/`):

| Agente | Papel |
|---|---|
| `ChatIntentAgent` | Classifica a pergunta: conversa geral, pergunta sobre os dados ou pedido de dashboard |
| `ChatAgent` | Conversa geral, com suporte a imagens (visão) |
| `DataAgent` | Responde perguntas sobre o dataset chamando **ferramentas** por conta própria (tool calling) |
| `DashboardPlannerAgent` | Planeja os gráficos (devolve JSON; é reinvocado até 3 vezes se o JSON for inválido e até 3 rodadas se os gráficos vierem sem dados) |
| `DashboardGeneral/Specific Agent` | Geram o resumo geral e a análise de cada gráfico (um dataset) |
| `DashboardMultiGeneral/Specific Agent` | Equivalentes para **vários datasets** ao mesmo tempo |
| `AnalysisAgent` / `MultiAnalysisAgent` | Respondem perguntas de acompanhamento sobre um dashboard já gerado |

**Princípio central: o modelo planeja, o código calcula.** O LLM escolhe colunas, agregações e filtros; quem executa são as ferramentas determinísticas em `agents/tools/`:

- `PolarsTools` para datasets pequenos e médios;
- `SparkTools` quando o dataset ultrapassa `spark_threshold` (100 mil linhas);
- ambas herdam de `BaseTools`, que define o contrato do plano (`Plan`, `Filter`) e valida colunas e operações, erros viram `DataToolError`.

Assim os números dos gráficos vêm dos dados reais, e não de texto gerado pelo modelo.

### Geração de dashboards

1. O usuário envia um dataset e um prompt (`POST /agents/dashboard`).
2. O `AgentManager.dashboard(dataset, prompt)` inspeciona o schema e pede ao planner um plano de gráficos.
3. As ferramentas de dados calculam cada gráfico (limite de 100 gráficos).
4. Os agentes geral e específico escrevem a análise textual.
5. O resultado é devolvido junto com um **contexto** (`plan, schema, charts, engine, user_order`) que os *handles* guardam no cache, com dono e expiração, para perguntas posteriores (`analysis(context, question, history)`).

```mermaid
sequenceDiagram
    actor U as Usuário
    participant H as Handle /agents/dashboard
    participant M as AgentManager
    participant L as Modelo (LLM)
    participant T as Tools (Polars/Spark)
    participant C as Cache
    U->>H: dataset + prompt
    H->>M: dashboard(dataset, prompt)
    M->>L: schema + prompt (planner)
    L-->>M: plano de gráficos (JSON)
    M->>T: executa cada plano
    T-->>M: dados reais dos gráficos
    M->>L: escreve análise geral e por gráfico
    L-->>M: textos
    M-->>H: resultado + contexto
    H->>C: guarda contexto (dono + expiração)
    H-->>U: dashboard
```

O pacote `agents/` nunca sabe que o cache existe; quem guarda, expira e valida o dono do contexto é a camada de rotas.

### Chat com os dados

- Conversas e mensagens são persistidas (`conversations`, `messages`).
- **Imagens** (até 4, reduzidas para JPEG ≤ 1024 px no navegador) vão em `POST /agents/chat` e são enviadas ao modelo como `image_url`. Funciona com modelos de visão (por exemplo, Qwen2.5-VL); com modelo só de texto, a imagem não é vista.
- **Áudio** é gravado no navegador (`MediaRecorder`, até 120 s) e transcrito ao vivo pela `SpeechRecognition` do navegador (pt-BR; Chrome, Edge e Safari). O **modelo não ouve o áudio**: ele recebe o texto transcrito, editável antes do envio.
- A resposta é exibida com efeito de digitação feito no cliente (o backend não faz streaming).

### Colaboração e links de compartilhamento

- O dono convida outros usuários **pelo username exato**; o convidado aceita ou recusa, e o dono é notificado.
- Permissões: leitura, edição (salva a aparência dos gráficos) e total. Atualizar o dashboard e mudar o prompt são exclusivos do dono. O colaborador pode sair do dashboard.
- **Links de compartilhamento** (`/dashboard-share-links/`): token com permissão, validade (UTC) e contador de usos. Entrar pelo link cria uma colaboração já aceita, sem rebaixar acesso existente, e notifica o dono. Revogar o link não remove quem já entrou. No front, a rota é `/join/:token`.

### Painel administrativo

Hierarquia de cargos: **user < admin < owner**.

- Admins gerenciam usuários; o owner gerencia também admins e é o único que muda cargos.
- Recursos: estatísticas, listagem e detalhe de usuários, banir/desbanir (com motivo), excluir, renomear/excluir dashboards e enviar avisos (`POST /admin/notifications`).
- Ninguém pode mudar cargo, banir ou excluir a si mesmo, o que garante que sempre exista um admin.
- O **owner inicial** é criado por `GET/POST /admin/bootstrap` (página `/register/admin`), que só funciona enquanto nenhum usuário tiver cargo owner, com lock atômico no cache. O Google nunca cria admin.

### Persistência e cache

- **Banco**: SQLAlchemy 2 assíncrono. Sem `URL_DB`, usa **SQLite** em `data/data.db`; com uma URL `postgres://...`, o driver `asyncpg` é aplicado automaticamente. `Migrate` cria as tabelas e adiciona colunas novas em tabelas já existentes.
- **Cache**: com `REDIS_HOST` e `REDIS_PORT` usa **Redis**; sem eles, usa **diskcache** em `data/cache/`. As duas implementações expõem a mesma interface (`operations`).
- O **Aside** junta banco e cache: leituras passam pelo cache e escritas o invalidam. As rotas usam sempre o `database.aside`.

### Rate limit

Um middleware conta requisições em janelas de 60 s no cache: um limite **por cliente** (`RATE_LIMIT`; por usuário quando o token é válido, por IP nas rotas públicas) e outro **global** (`GLOBAL_RATE_LIMIT`). Ao exceder, responde `429`.

### Frontend

SPA em `script/interface/`: React 19 + TypeScript estrito + Vite, com Tailwind 4 e shadcn/ui, tema "Nebulosa" claro/escuro, animações com `motion` e 3D em CSS. Páginas: Login, Registro (com código), Recuperação de senha, Home, Chat, Dashboards, Fontes de dados, Colaborações, Configurações, Ajuda, Painel admin e entrada por link. Os erros da API são traduzidos em `utils/apiErrors.ts`. Em produção é servido pelo **Nginx**.

## Referência rápida da API

A documentação interativa completa (Swagger) fica em `http://localhost:8000/docs`.

| Prefixo | Principais rotas | Função |
|---|---|---|
| `/auth` | `POST /`, `/google`, `/refresh`, `/logout` | Login, login Google, renovação e saída |
| `/users` | `POST /`, `GET /`, `PATCH /`, `DELETE /`, `GET /lookup`, `POST /reset-password` | Conta e perfil |
| `/sender` | `/create-account`, `/change-password`, `/auth2`, `/delete-account` | Envio de códigos por e-mail |
| `/data-sources` | `POST/PATCH /file`, `POST/PATCH /sql`, `POST /sql/execute`, `GET /linked-dashboards` | Fontes de dados |
| `/dashboards` | CRUD, `GET /shared` | Dashboards próprios e compartilhados |
| `/dashboard-charts` | CRUD | Gráficos de um dashboard |
| `/dashboard-chart-settings` | CRUD | Aparência dos gráficos |
| `/dashboard-collaborations` | CRUD, `POST /respond` | Convites e permissões |
| `/dashboard-share-links` | `POST`, `GET`, `DELETE`, `GET /preview`, `POST /join` | Links de compartilhamento |
| `/collaboration-notifications` | CRUD, `PATCH /read-all` | Notificações |
| `/conversations`, `/messages` | CRUD | Histórico do chat |
| `/agents` | `/chat`, `/chat-intent`, `/data`, `/dashboard`, `/analysis`, `/multi-analysis`, e um endpoint por agente do dashboard | Agentes de IA |
| `/admin` | `/bootstrap`, `/stats`, `/users`, `/dashboards`, `/notifications` | Painel administrativo |

## Modelo de dados

```mermaid
erDiagram
    USERS ||--o{ DATA_SOURCES : possui
    USERS ||--o{ DASHBOARDS : possui
    USERS ||--o{ CONVERSATIONS : possui
    CONVERSATIONS ||--o{ MESSAGES : contem
    DASHBOARDS ||--o{ DASHBOARD_CHARTS : contem
    DASHBOARD_CHARTS ||--o{ DASHBOARD_CHART_SETTINGS : "aparencia"
    DASHBOARDS ||--o{ DASHBOARD_COLLABORATIONS : "compartilhado via"
    DASHBOARDS ||--o{ DASHBOARD_SHARE_LINKS : "link"
    USERS ||--o{ COLLABORATION_NOTIFICATIONS : recebe
```

## Estrutura de pastas

```text
DataPilot/
├── compose.yml                 # redis + server + interface
├── Dockerfile.server           # Python 3.14 + Uvicorn
├── Dockerfile.interface        # build com Node + servido por Nginx
├── requirements.txt
├── .github/workflows/server.yaml
├── tests/
│   ├── unit/                   # agents, auth, cache, database, google, sender, settings, tools
│   ├── integration/            # agents, aside
│   └── functional/routes.py    # testa as rotas contra o servidor no ar
└── script/
    ├── backend/
    │   ├── main.py             # app, rotas, middleware, CORS
    │   ├── lifespan.py         # criação dos serviços
    │   ├── settings.py         # leitura do .env
    │   ├── midlleware.py       # rate limit
    │   ├── handles/            # rotas
    │   ├── schema/             # Pydantic
    │   ├── agents/             # agentes, prompts e tools (Polars/Spark)
    │   ├── repository/         # database, cache e aside
    │   ├── auth/ session.py    # JWT, hash e cookies
    │   ├── ingestion/          # leitura de arquivos
    │   ├── sender/             # e-mail + templates
    │   └── oauth/              # Google
    └── interface/              # frontend React + TS
```

## Como rodar

### Com Docker (recomendado)

```bash
# 1. crie o .env (veja a seção abaixo)
# 2. suba tudo
docker compose up --build
```

- Interface: <http://localhost:5173>
- API: <http://localhost:8000> (documentação em `/docs`)

> O `compose.yml` copia o código para dentro da imagem: depois de qualquer mudança, rode `docker compose up --build`.

### Sem Docker

```bash
# backend (Python 3.14)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn script.backend.main:app --port 8000 --reload

# frontend
cd script/interface
npm ci
npm run dev        # http://localhost:5173
```

Sem `URL_DB` e sem Redis, o projeto roda 100% local com SQLite e cache em disco.

### Modelo de linguagem

Suba um servidor compatível com OpenAI, por exemplo o LM Studio (`lms server start`), e aponte `BASE_URL` e `MODEL` para ele. Para imagens, use um modelo com visão.

## Variáveis de ambiente

Crie um arquivo `.env` na raiz:

| Variável | Obrigatória | Descrição |
|---|:---:|---|
| `ORIGIN` | ✅ | Origem do frontend (CORS), ex.: `http://localhost:5173` |
| `RATE_LIMIT` | ✅ | Requisições por minuto por cliente |
| `GLOBAL_RATE_LIMIT` | ✅ | Requisições por minuto no total |
| `SENDER_USER` / `SENDER_PASSWORD` | ✅ | Conta Gmail e senha de app para enviar códigos |
| `JWT_SECRET` | | Segredo dos tokens |
| `URL_DB` | | URL do banco; vazio = SQLite em `data/data.db` |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD` | | Redis; vazio = cache em disco |
| `BASE_URL` / `API_KEY` / `MODEL` / `TEMPERATURE` | | Servidor e modelo de linguagem |
| `COOKIE_SECURE` / `COOKIE_SAMESITE` | | Atributos dos cookies de sessão (`true`/`lax` etc.) |
| `CORS_ALLOWED_ORIGINS` | | Origens permitidas adicionais |
| `GOOGLE_CLIENT_ID` | | Client ID OAuth web; vazio = rota Google responde 503 |
| `VITE_API_URL` | | Endereço da API como o navegador o enxerga |
| `VITE_GOOGLE_CLIENT_ID` | | Mesmo client ID, para o botão no front (vazio = botão oculto) |

No console do Google, adicione a origem do front (ex.: `http://localhost:5173`) em "Origens JavaScript autorizadas".

## Testes e CI

Os testes ficam em `tests/` e são executados como módulos:

```bash
python -m tests.unit.auth
python -m tests.integration.aside
FUNCTIONAL_URL=http://localhost:8000 python -m tests.functional.routes
```

O workflow `.github/workflows/server.yaml` roda em push e pull request para `main` e `develop`: instala as dependências, gera um `.env` de CI, sobe `redis` e `server` com Docker Compose, espera `/docs` responder e executa, nessa ordem, os testes **unitários**, de **integração** e **funcionais**. Se algo falhar, os logs dos containers são exibidos.

O frontend é verificado com `npm run typecheck` e `npm run build`.

## Limitações conhecidas

- Fontes de dados por **endereço web** ainda não existem; há arquivo e SQL (somente PostgreSQL).
- O chat **não faz streaming** real; o efeito de digitação é simulado no cliente.
- O modelo **não processa áudio**, apenas a transcrição feita pelo navegador.
- Imagens de turnos antigos não são reenviadas ao modelo nas mensagens seguintes.
- Com SQLite e cache em disco, o backend deve rodar em **um único processo**; para vários processos, use PostgreSQL e Redis.

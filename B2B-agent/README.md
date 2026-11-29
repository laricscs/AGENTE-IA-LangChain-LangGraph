# B2B Customer Success AI Agent

Agente de Inteligência Artificial desenvolvido para apoiar analistas de Customer Success em operações de uma plataforma SaaS B2B, utilizando linguagem natural para consultar empresas, verificar assinaturas e realizar a inclusão de créditos extras com validação das regras de negócio.

## 1. Objetivo do projeto

O projeto tem como objetivo desenvolver um agente inteligente capaz de simplificar operações de Customer Success, permitindo que analistas interajam com uma plataforma SaaS por meio de linguagem natural, sem precisar conhecer identificadores internos ou executar manualmente diferentes chamadas à API.

O agente interpreta as solicitações, identifica a empresa, consulta os dados da assinatura, valida as condições da operação e, quando autorizado, executa a inclusão de créditos extras.

A solução foi desenvolvida utilizando LangChain e LangGraph para estruturar o comportamento do agente, integrando-se a uma API SaaS por meio de requisições HTTP.

## 2. Arquitetura do agente

A arquitetura utiliza LangGraph para orquestrar o fluxo de execução do agente, organizando as etapas de interpretação, execução de ferramentas, validação, atualização do estado e resposta ao usuário.

O LangChain realiza a integração com o modelo de linguagem e disponibiliza as ferramentas utilizadas pelo agente.

### Diagrama da arquitetura

![Diagrama da arquitetura B2B Agent](../Img/grafo_b2b.png)

### Principais componentes

| Componente | Responsabilidade |
|---|---|
| LangGraph | Orquestra o fluxo de execução por meio de nós, arestas e condições de transição. |
| LangChain | Integra o modelo de linguagem e as ferramentas. |
| Groq | Disponibiliza o modelo de linguagem utilizado pelo agente. |
| FastAPI | Expõe o agente por meio de uma API HTTP. |
| API SaaS | Fornece os dados das empresas e assinaturas e executa a inclusão de créditos. |
| PostgreSQL | Armazena os dados utilizados pela API SaaS. |

## 3. Funcionalidades implementadas

### 3.1. Busca de empresas

O agente permite localizar empresas pelo nome fantasia informado em linguagem natural.

Endpoint utilizado:

`GET /empresas?nome=...`

Funcionalidades:
- Pesquisa por nome completo ou parcial.
- Identificação do `empresa_id`.
- Tratamento de empresas inexistentes.
- Identificação de resultados ambíguos.
- Solicitação de escolha do usuário quando existem empresas com nomes semelhantes.

**Evidência — Teste 1: Busca de empresas e tratamento de ambiguidade**

![Teste de ambiguidade](../Img/02-Teste_ambiguidade.png)

### 3.2. Consulta de assinatura e saldo de créditos

Após identificar a empresa, o agente consulta suas assinaturas para recuperar as informações necessárias à operação.

Endpoint utilizado:

`GET /assinaturas/{empresa_id}`

Informações consultadas:
- `assinatura_id`;
- Plano contratado;
- Status da assinatura;
- Saldo atual de créditos de API.

**Evidência — Teste 2: Consulta da situação da empresa e assinatura**

![Consulta da situação da empresa](../Img/03- Teste_de_situação_da_empresa.png)

### 3.3. Validação e inclusão de créditos extras

O agente permite solicitar a inclusão de créditos adicionais, respeitando as regras de negócio estabelecidas.

Endpoint utilizado:

`POST /assinaturas/{assinatura_id}/creditos`

Antes de executar a operação, são verificadas as seguintes condições:

- A assinatura deve estar ativa.
- A quantidade solicitada deve ser um número inteiro positivo.
- O limite máximo é de 3.000 créditos extras por operação.
- O motivo da solicitação deve ser informado.
- A operação depende da confirmação explícita do usuário.

Quando todas as condições são atendidas, o agente executa a inclusão por meio da API SaaS e retorna o resultado da operação.

**Evidência — Teste 3: Inclusão de créditos com validação e confirmação**

![Inclusão de créditos](../Img/04- Teste_créditos.png)

### 3.4. Tratamento de solicitações acima do limite permitido

O agente também impede operações que ultrapassem o limite de 3.000 créditos por solicitação.

Quando o usuário solicita uma quantidade superior ao permitido, o agente recusa a operação e apresenta uma justificativa, sem realizar a chamada de inclusão à API SaaS.

**Evidência — Teste 4: Bloqueio de solicitação acima de 3.000 créditos**

![Bloqueio de créditos acima do limite](../Img/05_crédito_acima_3000.png)

## 4. Regras de negócio

| Regra | Comportamento esperado |
|---|---|
| Empresa inexistente | Informar que nenhuma empresa foi encontrada. |
| Empresa ambígua | Apresentar as opções e solicitar escolha. |
| Assinatura inexistente | Informar que não existem assinaturas cadastradas. |
| Assinatura inativa | Bloquear a inclusão de créditos. |
| Quantidade inválida | Recusar valores não positivos. |
| Limite operacional | Permitir até 3.000 créditos por operação. |
| Motivo inválido | Solicitar um motivo válido. |
| Confirmação | Exigir confirmação explícita antes da inclusão. |

O agente possui ferramentas limitadas às operações necessárias ao escopo do projeto: consulta de empresas, consulta de assinaturas e inclusão de créditos. Alterações de plano, cancelamentos e outras operações fora do escopo não são permitidas.

## 5. Tecnologias utilizadas

- Python 3.12+
- LangChain
- LangGraph
- Groq API
- FastAPI
- Pydantic
- HTTPX
- Uvicorn
- PostgreSQL
- Docker
- UV

## 6. Estrutura do projeto

```text
AGENTE-IA-LangChain-LangGraph/
│
├── Img/
│   ├── grafo_b2b.png
│   ├── 02-Teste_ambiguidade.png
│   ├── 03- Teste_de_situação_da_empresa.png
│   ├── 04- Teste_créditos.png
│   └── 05_crédito_acima_3000.png
│
└── B2B-agent/
    ├── agent/
    │   ├── __init__.py
    │   ├── graph.py
    │   ├── prompts.py
    │   ├── state.py
    │   ├── tools.py
    │   └── validation.py
    │
    ├── api/
    │   ├── __init__.py
    │   └── server.py
    │
    ├── .env.example
    ├── .gitignore
    ├── pyproject.toml
    ├── uv.lock
    └── README.md
```

## 7. Configuração e execução

### Pré-requisitos

- Python 3.12 ou superior.
- UV instalado.
- Docker instalado.
- API SaaS disponível.
- Chave de API da Groq.

### 7.1. Clonar o repositório

```powershell
git clone https://github.com/laricscs/AGENTE-IA-LangChain-LangGraph.git

cd AGENTE-IA-LangChain-LangGraph/B2B-agent
```

### 7.2. Instalar as dependências

```powershell
uv sync
```

### 7.3. Configurar as variáveis de ambiente

Crie um arquivo `.env` na pasta `B2B-agent`, utilizando o `.env.example` como referência.

Configure:

```env
GROQ_API_KEY=sua_chave_groq
SAAS_API_BASE_URL=http://localhost:8002
```

**Importante:** não compartilhe nem versione o arquivo `.env`. Ele contém credenciais privadas.

### 7.4. Iniciar a API SaaS

A API SaaS deve estar disponível e com seus serviços de banco de dados ativos.

### 7.5. Executar o agente

Dentro da pasta `B2B-agent`, execute:

```powershell
uv run uvicorn api.server:app --reload --port 8003
```

### 7.6. Acessar a documentação

A documentação interativa da API do agente estará disponível em:

http://localhost:8003/docs

A API SaaS utilizada pelo agente estará disponível em:

http://localhost:8002/docs

## 8. Segurança e tratamento de erros

A implementação contempla:

- Armazenamento de credenciais em variáveis de ambiente.
- Exclusão do arquivo `.env` do versionamento.
- Validação de parâmetros utilizando Pydantic.
- Tratamento de erros HTTP e falhas de comunicação.
- Controle de confirmação antes de operações de escrita.
- Restrição das ferramentas às operações permitidas no escopo do projeto.
- Controle do fluxo conversacional por meio do estado do LangGraph.

## 9. Repositório

**GitHub:** [AGENTE-IA-LangChain-LangGraph](https://github.com/laricscs/AGENTE-IA-LangChain-LangGraph)

Projeto desenvolvido como parte do desafio técnico de Agentes de Inteligência Artificial — SCTECH.
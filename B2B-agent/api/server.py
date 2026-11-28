
from threading import RLock
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from langchain_core.messages import HumanMessage, AIMessage

from agent.graph import grafo


# ============================================================
# 1. CONFIGURAÇÃO DA API
# ============================================================

app = FastAPI(
    title="B2B Customer Success Agent",
    description="API de atendimento inteligente para operações SaaS B2B.",
    version="1.0.0"
)

# Armazenamento temporário das conversas
# Cada thread_id representa uma conversa independente.

SESSOES: dict[str, dict] = {}

# Evita alterações simultâneas no estado da mesma sessão.
LOCK = RLock()


# ============================================================
# 2. MODELO DE ENTRADA
# ============================================================

class ChatRequest(BaseModel):
    """Dados recebidos para conversar com o agente."""

    mensagem: str = Field(
        min_length=1,
        description="Mensagem enviada pelo analista."
    )

    thread_id: str | None = Field(
        default=None,
        description="Identificador da conversa. Reutilize para continuar."
    )


# ============================================================
# 3. FUNÇÃO AUXILIAR
# ============================================================

def obter_resposta(estado: dict) -> str:
    """Recupera a última resposta textual do agente."""

    resultado = estado.get("resultado")

    if resultado:
        return str(resultado)

    for mensagem in reversed(estado.get("messages", [])):
        if isinstance(mensagem, AIMessage) and mensagem.content:
            return str(mensagem.content)

    return "O agente não retornou uma resposta."


# ============================================================
# 4. VERIFICAÇÃO DE SAÚDE
# ============================================================

@app.get("/health")
def health_check():
    """Verifica se a API do agente está funcionando."""

    return {
        "status": "ok",
        "servico": "B2B Customer Success Agent"
    }


# ============================================================
# 5. ENDPOINT DE CONVERSAÇÃO
# ============================================================

@app.post("/chat")
def conversar(request: ChatRequest):
    """
    Recebe uma mensagem e executa o fluxo do LangGraph.

    Se a conversa já existir, recupera o histórico e
    os dados operacionais da sessão.
    """

    thread_id = request.thread_id or str(uuid4())

    with LOCK:

        estado_anterior = SESSOES.get(thread_id, {})

        # Recupera o histórico existente
        mensagens = list(
            estado_anterior.get("messages", [])
        )

        # Adiciona a nova mensagem do analista
        mensagens.append(
            HumanMessage(content=request.mensagem)
        )

        # Prepara o estado de entrada
        entrada = {
            **estado_anterior,
            "messages": mensagens,
            "iteracoes": 0
        }

        try:
            resultado = grafo.invoke(
                entrada,
                config={
                    "recursion_limit": 30
                }
            )

            # Armazena o estado para a próxima mensagem
            SESSOES[thread_id] = resultado

        except Exception as erro:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Erro durante a execução do agente. "
                    "Verifique os logs da aplicação."
                )
            ) from erro

    # Recupera a resposta
    resposta = obter_resposta(resultado)

    # Identifica a situação da conversa
    if resultado.get("aguardando_confirmacao"):
        status = "aguardando_confirmacao"

    elif resultado.get("operacao_executada"):
        status = "concluido"

    else:
        status = "respondido"

    return {
        "thread_id": thread_id,
        "status": status,
        "resposta": resposta,
        "dados": {
            "empresa_id": resultado.get("empresa_id"),
            "nome_empresa": resultado.get("nome_empresa"),
            "assinatura_id": resultado.get("assinatura_id"),
            "plano": resultado.get("plano"),
            "status_assinatura": resultado.get("status_assinatura"),
            "saldo_atual": resultado.get("saldo_atual"),
            "creditos_solicitados": resultado.get("creditos_solicitados"),
            "validacao_aprovada": resultado.get("validacao_aprovada", False),
            "aguardando_confirmacao": resultado.get(
                "aguardando_confirmacao", False
            ),
            "operacao_executada": resultado.get(
                "operacao_executada", False
            )
        }
    }

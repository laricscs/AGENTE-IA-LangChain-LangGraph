
import json
import os
import re
import unicodedata

from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langchain_groq import ChatGroq
from langchain.tools import tool
from langchain_core.messages import (
    SystemMessage,
    AIMessage,
    ToolMessage,
    HumanMessage
)

from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

# ============================================================
# 1. CONFIGURAÇÕES E VARIÁVEIS DE AMBIENTE
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)

if not os.getenv("GROQ_API_KEY"):
    raise ValueError(
        "GROQ_API_KEY não encontrada. Verifique o arquivo .env."
    )

LIMITE_ITERACOES = 8

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)

# ============================================================
# 2. IMPORTAÇÃO DAS FERRAMENTAS E REGRAS
# ============================================================

from agent.state import AgentState
from agent.prompts import SYSTEM_PROMPT

from agent.tools import (
    buscar_empresa,
    consultar_assinatura,
    incluir_creditos
)

from agent.validation import validar_inclusao_creditos


# ============================================================
# 3. FERRAMENTA DE FORMALIZAÇÃO
# ============================================================

class SolicitarInclusaoInput(BaseModel):
    """Dados necessários para formalizar uma inclusão."""

    empresa_id: int = Field(gt=0)
    assinatura_id: int = Field(gt=0)

    quantidade: int = Field(
        gt=0,
        description="Quantidade positiva de créditos solicitada."
    )

    motivo: str = Field(min_length=3)


@tool(args_schema=SolicitarInclusaoInput)
def solicitar_inclusao(
    empresa_id: int,
    assinatura_id: int,
    quantidade: int,
    motivo: str
) -> dict:
    """
    Formaliza uma solicitação de inclusão de créditos.

    Não realiza alterações na API SaaS.
    Encaminha os dados para validação pelo LangGraph.
    """

    return {
        "empresa_id": empresa_id,
        "assinatura_id": assinatura_id,
        "quantidade": quantidade,
        "motivo": motivo
    }


# ============================================================
# 4. CONFIGURAÇÃO DAS FERRAMENTAS DO MODELO
# ============================================================

ferramentas_modelo = [
    buscar_empresa,
    consultar_assinatura,
    solicitar_inclusao
]

llm_com_ferramentas = llm.bind_tools(ferramentas_modelo)

# Mantemos a formalização obrigatória para solicitações
# completas em assinaturas ATIVAS.
llm_solicitacao_obrigatoria = llm.bind_tools(
    [solicitar_inclusao],
    tool_choice="solicitar_inclusao"
)

ferramentas_consulta = [
    buscar_empresa,
    consultar_assinatura
]

ferramentas_node = ToolNode(ferramentas_consulta)


# ============================================================
# 5. FUNÇÕES AUXILIARES
# ============================================================

def converter_resultado(conteudo: Any) -> Any:
    """Converte resultados JSON para estruturas Python."""

    if isinstance(conteudo, str):
        try:
            return json.loads(conteudo)
        except (json.JSONDecodeError, TypeError):
            return conteudo

    return conteudo


def obter_ultima_mensagem_humana(state: AgentState):
    """Localiza a mensagem mais recente do analista."""

    for mensagem in reversed(state.get("messages", [])):
        if isinstance(mensagem, HumanMessage):
            return mensagem

    return None


def normalizar_texto(texto: str) -> str:
    """Normaliza texto para comparação."""

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    )

    texto = texto.lower().strip()
    texto = re.sub(r"[^\w\s]", "", texto)

    return " ".join(texto.split())


def obter_historico_humano(state: AgentState) -> str:
    """Reúne as mensagens do analista para verificar os dados informados."""

    mensagens = [
        str(mensagem.content)
        for mensagem in state.get("messages", [])
        if isinstance(mensagem, HumanMessage)
    ]

    return normalizar_texto(" ".join(mensagens))


def possui_dados_explicitos_para_inclusao(state: AgentState) -> bool:
    """
    Verifica se o analista informou quantidade e motivo.

    Evita formalizar uma solicitação quando faltam informações.
    """

    historico = obter_historico_humano(state)

    possui_intencao = bool(
        re.search(
            r"\b(incluir|adicionar|acrescentar|inclusao)\b",
            historico
        )
    )

    possui_quantidade = bool(
        re.search(
            r"\b\d+\s*creditos?\b",
            historico
        )
    )

    correspondencia_motivo = re.search(
        r"\b(motivo|justificativa)\s*(?:e|:)?\s*(.+)",
        historico
    )

    possui_motivo = (
        correspondencia_motivo is not None
        and len(correspondencia_motivo.group(2).strip()) >= 3
    )

    return (
        possui_intencao
        and possui_quantidade
        and possui_motivo
    )


def obter_empresa_e_assinatura_unicas(state: AgentState):
    """
    Retorna empresa e assinatura somente quando existe
    exatamente uma correspondência de cada.
    """

    empresas = state.get("empresas_encontradas", [])
    assinaturas = state.get("assinaturas_encontradas", [])

    if not isinstance(empresas, list) or len(empresas) != 1:
        return None, None

    if not isinstance(assinaturas, list) or len(assinaturas) != 1:
        return None, None

    return empresas[0], assinaturas[0]


def assinatura_esta_ativa(state: AgentState) -> bool:
    """Verifica se a única assinatura encontrada está ativa."""

    _, assinatura = obter_empresa_e_assinatura_unicas(state)

    if assinatura is None:
        return False

    status = str(
        assinatura.get("status", "")
    ).strip().upper()

    return status == "ATIVA"


def deve_bloquear_assinatura_inativa(state: AgentState) -> bool:
    """
    Identifica uma solicitação completa vinculada a uma
    assinatura que não está ativa.

    O bloqueio ocorre antes de chamar o modelo.
    """

    empresa, assinatura = obter_empresa_e_assinatura_unicas(state)

    if empresa is None or assinatura is None:
        return False

    possui_solicitacao_completa = (
        possui_dados_explicitos_para_inclusao(state)
    )

    status = str(
        assinatura.get("status", "")
    ).strip().upper()

    return (
        possui_solicitacao_completa
        and status != "ATIVA"
    )


def deve_forcar_solicitacao(state: AgentState) -> bool:
    """
    Obriga a formalização quando empresa e assinatura
    foram identificadas sem ambiguidade, a assinatura está
    ativa e o pedido está completo.
    """

    empresa, assinatura = obter_empresa_e_assinatura_unicas(state)

    return (
        empresa is not None
        and assinatura is not None
        and assinatura_esta_ativa(state)
        and possui_dados_explicitos_para_inclusao(state)
    )


# ============================================================
# 6. NÓ DO AGENTE
# ============================================================

def agente_node(state: AgentState) -> dict:
    """Interpreta a mensagem e decide quais ferramentas utilizar."""

    # Regra de negócio determinística:
    # uma assinatura inativa nunca pode receber créditos.
    #
    # O bloqueio acontece antes de chamar a Groq.
    if deve_bloquear_assinatura_inativa(state):

        empresa, assinatura = obter_empresa_e_assinatura_unicas(state)

        mensagem = (
            "Não é possível incluir créditos porque a assinatura "
            "da empresa está INATIVA.\n\n"
            f"**Empresa:** {empresa.get('nome_fantasia')}\n"
            f"**ID da empresa:** {empresa.get('id')}\n"
            f"**Assinatura:** {assinatura.get('id')}\n"
            f"**Plano:** {assinatura.get('plano')}\n"
            f"**Status:** {assinatura.get('status')}\n"
            f"**Saldo atual:** {assinatura.get('saldo_creditos_api')}\n\n"
            "A inclusão de créditos foi bloqueada. "
            "Nenhuma alteração foi realizada.\n\n"
            "A ativação da assinatura não faz parte das operações "
            "permitidas por este agente. Entre em contato com "
            "a equipe responsável pela gestão da assinatura."
        )

        return {
            "validacao_aprovada": False,
            "aguardando_confirmacao": False,
            "operacao_executada": False,
            "mensagem_validacao": mensagem,
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ],
            "iteracoes": state.get("iteracoes", 0) + 1
        }

    mensagens = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state.get("messages", [])
    ]

    # Assinatura ativa e solicitação completa:
    # formalização obrigatória.
    if deve_forcar_solicitacao(state):
        resposta = llm_solicitacao_obrigatoria.invoke(mensagens)

    # Demais situações:
    # o modelo pode responder normalmente ou consultar ferramentas.
    else:
        resposta = llm_com_ferramentas.invoke(mensagens)

    return {
        "messages": [resposta],
        "iteracoes": state.get("iteracoes", 0) + 1
    }


# ============================================================
# 7. ATUALIZAÇÃO DO ESTADO
# ============================================================

def atualizar_estado_node(state: AgentState) -> dict:
    """Atualiza os dados operacionais com o resultado da ferramenta."""

    mensagens = state.get("messages", [])

    mensagem_ferramenta = next(
        (
            mensagem
            for mensagem in reversed(mensagens)
            if isinstance(mensagem, ToolMessage)
        ),
        None
    )

    if mensagem_ferramenta is None:
        return {}

    resultado = converter_resultado(
        mensagem_ferramenta.content
    )

    atualizacoes = {}

    if not isinstance(resultado, list):

        mensagem_erro = (
            resultado.get("erro", "Não foi possível consultar a API.")
            if isinstance(resultado, dict)
            else str(resultado)
        )

        return {
            "resultado": mensagem_erro,
            "messages": [
                AIMessage(content=mensagem_erro)
            ]
        }

    if mensagem_ferramenta.name == "buscar_empresa":

        atualizacoes.update({
            "empresas_encontradas": resultado,
            "empresa_id": None,
            "nome_empresa": None,
            "assinaturas_encontradas": [],
            "assinatura_id": None,
            "plano": None,
            "status_assinatura": None,
            "saldo_atual": None
        })

        if len(resultado) == 1:
            atualizacoes["empresa_id"] = resultado[0].get("id")
            atualizacoes["nome_empresa"] = (
                resultado[0].get("nome_fantasia")
            )

    elif mensagem_ferramenta.name == "consultar_assinatura":

        atualizacoes["assinaturas_encontradas"] = resultado

        if len(resultado) == 1:

            assinatura = resultado[0]

            atualizacoes.update({
                "assinatura_id": assinatura.get("id"),
                "empresa_id": assinatura.get("empresa_id"),
                "plano": assinatura.get("plano"),
                "status_assinatura": assinatura.get("status"),
                "saldo_atual": assinatura.get("saldo_creditos_api")
            })

    return atualizacoes


# ============================================================
# 8. VALIDAÇÃO DA SOLICITAÇÃO
# ============================================================

def bloquear_validacao(mensagem: str) -> dict:
    """Bloqueia uma solicitação que não atende às regras."""

    return {
        "validacao_aprovada": False,
        "aguardando_confirmacao": False,
        "operacao_executada": False,
        "mensagem_validacao": mensagem,
        "resultado": mensagem,
        "messages": [
            AIMessage(content=mensagem)
        ]
    }


def validar_node(state: AgentState) -> dict:
    """Valida os dados antes de solicitar autorização."""

    ultima_mensagem = state["messages"][-1]
    chamadas = getattr(ultima_mensagem, "tool_calls", [])

    chamadas_inclusao = [
        chamada
        for chamada in chamadas
        if chamada["name"] == "solicitar_inclusao"
    ]

    if len(chamadas) != 1 or len(chamadas_inclusao) != 1:
        return bloquear_validacao(
            "A solicitação precisa ser formalizada separadamente "
            "das demais ferramentas."
        )

    dados = chamadas_inclusao[0]["args"]

    empresa_id = dados["empresa_id"]
    assinatura_id = dados["assinatura_id"]

    empresas = state.get("empresas_encontradas", [])

    empresa_selecionada = [
        empresa
        for empresa in empresas
        if empresa.get("id") == empresa_id
    ]

    if len(empresa_selecionada) != 1:
        return bloquear_validacao(
            "A empresa não foi confirmada pelos resultados "
            "da consulta. Pesquise novamente."
        )

    assinaturas = state.get("assinaturas_encontradas", [])

    assinatura_selecionada = [
        assinatura
        for assinatura in assinaturas
        if assinatura.get("id") == assinatura_id
        and assinatura.get("empresa_id") == empresa_id
    ]

    if len(assinatura_selecionada) != 1:
        return bloquear_validacao(
            "A assinatura não foi confirmada para a empresa escolhida."
        )

    resultado = validar_inclusao_creditos(
        empresas_encontradas=empresa_selecionada,
        assinaturas_encontradas=assinaturas,
        assinatura_id=assinatura_id,
        creditos_solicitados=dados["quantidade"],
        motivo=dados["motivo"]
    )

    if not resultado["valido"]:
        return bloquear_validacao(resultado["mensagem"])

    empresa = empresa_selecionada[0]
    assinatura = assinatura_selecionada[0]

    mensagem = (
        "A solicitação foi validada e está aguardando sua autorização.\n\n"
        f"**Empresa:** {empresa.get('nome_fantasia')}\n"
        f"**ID da empresa:** {empresa_id}\n"
        f"**Assinatura:** {assinatura_id}\n"
        f"**Plano:** {assinatura.get('plano')}\n"
        f"**Status:** {assinatura.get('status')}\n"
        f"**Saldo atual:** {assinatura.get('saldo_creditos_api')}\n"
        f"**Créditos solicitados:** {dados['quantidade']}\n"
        f"**Motivo:** {dados['motivo']}\n\n"
        "Para executar a operação, responda **CONFIRMO**. "
        "Para desistir, responda **CANCELAR**."
    )

    return {
        "empresa_id": empresa_id,
        "nome_empresa": empresa.get("nome_fantasia"),
        "assinatura_id": assinatura_id,
        "plano": assinatura.get("plano"),
        "status_assinatura": assinatura.get("status"),
        "saldo_atual": assinatura.get("saldo_creditos_api"),
        "creditos_solicitados": dados["quantidade"],
        "motivo": dados["motivo"],
        "validacao_aprovada": True,
        "mensagem_validacao": mensagem,
        "aguardando_confirmacao": True,
        "operacao_executada": False,
        "resultado": mensagem,
        "messages": [
            AIMessage(content=mensagem)
        ]
    }


# ============================================================
# 9. CONFIRMAÇÃO E EXECUÇÃO
# ============================================================

def confirmar_node(state: AgentState) -> dict:
    """
    Interpreta a confirmação do analista.

    Revalida os dados e executa a inclusão somente após autorização.
    Atualiza o saldo no estado com o retorno da API SaaS.
    """

    mensagem_humana = obter_ultima_mensagem_humana(state)

    if mensagem_humana is None:
        return {}

    texto = normalizar_texto(
        str(mensagem_humana.content)
    )

    confirmacoes = {
        "confirmo",
        "confirmar",
        "autorizo",
        "sim autorizo",
        "sim confirmo",
        "confirmo a inclusao",
        "pode incluir",
        "pode prosseguir"
    }

    cancelamentos = {
        "cancelar",
        "cancelo",
        "nao",
        "nao autorizo",
        "nao confirmo",
        "desistir"
    }

    if texto in cancelamentos:

        mensagem = (
            "A solicitação foi cancelada. "
            "Nenhum crédito foi adicionado."
        )

        return {
            "aguardando_confirmacao": False,
            "validacao_aprovada": False,
            "operacao_executada": False,
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ]
        }

    if texto not in confirmacoes:

        mensagem = (
            "A solicitação continua aguardando autorização. "
            "Responda CONFIRMO para executar ou CANCELAR para desistir."
        )

        return {
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ]
        }

    empresa_id = state.get("empresa_id")
    assinatura_id = state.get("assinatura_id")
    nome_empresa = state.get("nome_empresa")

    quantidade = state.get("creditos_solicitados")
    motivo = state.get("motivo")

    if not all([
        empresa_id,
        assinatura_id,
        nome_empresa,
        quantidade,
        motivo,
        state.get("validacao_aprovada"),
        state.get("aguardando_confirmacao")
    ]):
        return bloquear_validacao(
            "Não foi possível recuperar os dados da solicitação."
        )

    # --------------------------------------------------------
    # Consulta novamente a empresa.
    # --------------------------------------------------------

    empresas_atuais = buscar_empresa.invoke({
        "nome": nome_empresa
    })

    if not isinstance(empresas_atuais, list):
        return bloquear_validacao(
            "Não foi possível confirmar a empresa na API SaaS."
        )

    empresa_atual = [
        empresa
        for empresa in empresas_atuais
        if empresa.get("id") == empresa_id
    ]

    if len(empresa_atual) != 1:
        return bloquear_validacao(
            "A empresa não foi confirmada na consulta atual."
        )

    # --------------------------------------------------------
    # Consulta novamente a assinatura.
    # --------------------------------------------------------

    assinaturas_atuais = consultar_assinatura.invoke({
        "empresa_id": empresa_id
    })

    if not isinstance(assinaturas_atuais, list):
        return bloquear_validacao(
            "Não foi possível consultar a assinatura novamente."
        )

    assinatura_atual = [
        assinatura
        for assinatura in assinaturas_atuais
        if assinatura.get("id") == assinatura_id
        and assinatura.get("empresa_id") == empresa_id
    ]

    if len(assinatura_atual) != 1:
        return bloquear_validacao(
            "A assinatura não foi confirmada na consulta atual."
        )

    # --------------------------------------------------------
    # Executa novamente as regras de negócio.
    # --------------------------------------------------------

    resultado_validacao = validar_inclusao_creditos(
        empresas_encontradas=empresa_atual,
        assinaturas_encontradas=assinaturas_atuais,
        assinatura_id=assinatura_id,
        creditos_solicitados=quantidade,
        motivo=motivo
    )

    if not resultado_validacao["valido"]:
        return bloquear_validacao(
            resultado_validacao["mensagem"]
        )

    # --------------------------------------------------------
    # Executa a inclusão na API SaaS.
    # --------------------------------------------------------

    try:
        resposta = incluir_creditos.invoke({
            "assinatura_id": assinatura_id,
            "quantidade": quantidade,
            "motivo": motivo
        })

    except Exception:
        mensagem = (
            "Não foi possível confirmar o resultado da operação. "
            "Consulte o saldo na API antes de tentar novamente."
        )

        return {
            "aguardando_confirmacao": False,
            "validacao_aprovada": False,
            "operacao_executada": False,
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ]
        }

    if isinstance(resposta, dict) and "erro" in resposta:

        mensagem = (
            "A API SaaS não confirmou a inclusão: "
            + str(resposta["erro"])
        )

        return {
            "aguardando_confirmacao": False,
            "validacao_aprovada": False,
            "operacao_executada": False,
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ]
        }

    # --------------------------------------------------------
    # ATUALIZAÇÃO DO SALDO NO ESTADO DO LANGGRAPH
    # --------------------------------------------------------

    novo_saldo = None

    if isinstance(resposta, dict):
        novo_saldo = resposta.get("saldo_creditos_api")

    if (
        not isinstance(novo_saldo, int)
        or isinstance(novo_saldo, bool)
        or novo_saldo < 0
    ):
        mensagem_saldo = (
            "A operação foi confirmada pela API, mas não foi possível "
            "recuperar o saldo atualizado na resposta."
        )

        mensagem = (
            "Inclusão de créditos realizada com sucesso!\n\n"
            f"**Empresa:** {nome_empresa}\n"
            f"**Assinatura:** {assinatura_id}\n"
            f"**Créditos adicionados:** {quantidade}\n"
            f"**Motivo:** {motivo}\n\n"
            f"{mensagem_saldo}\n\n"
            f"**Resposta da API SaaS:** {resposta}"
        )

        return {
            "aguardando_confirmacao": False,
            "validacao_aprovada": True,
            "operacao_executada": True,
            "resultado": mensagem,
            "messages": [
                AIMessage(content=mensagem)
            ]
        }

    mensagem = (
        "Inclusão de créditos realizada com sucesso!\n\n"
        f"**Empresa:** {nome_empresa}\n"
        f"**Assinatura:** {assinatura_id}\n"
        f"**Créditos adicionados:** {quantidade}\n"
        f"**Motivo:** {motivo}\n\n"
        f"**Saldo anterior:** {state.get('saldo_atual')}\n"
        f"**Novo saldo confirmado:** {novo_saldo}"
    )

    return {
        "saldo_atual": novo_saldo,
        "aguardando_confirmacao": False,
        "validacao_aprovada": True,
        "operacao_executada": True,
        "resultado": mensagem,
        "messages": [
            AIMessage(content=mensagem)
        ]
    }


# ============================================================
# 10. NÓS DE FINALIZAÇÃO E LIMITE
# ============================================================

def finalizar_node(state: AgentState) -> dict:
    """Registra a resposta textual final do agente."""

    for mensagem in reversed(state.get("messages", [])):

        if isinstance(mensagem, AIMessage) and mensagem.content:

            conteudo = mensagem.content

            if isinstance(conteudo, list):
                conteudo = str(conteudo)

            return {
                "resultado": str(conteudo)
            }

    return {
        "resultado": "Não foi possível gerar uma resposta."
    }


def limite_iteracoes_node(state: AgentState) -> dict:
    """Encerra o processamento ao atingir o limite."""

    mensagem = (
        "A solicitação atingiu o limite de etapas de processamento. "
        "Reformule a solicitação."
    )

    return {
        "resultado": mensagem,
        "messages": [
            AIMessage(content=mensagem)
        ]
    }


# ============================================================
# 11. ROTEAMENTO DO GRAFO
# ============================================================

def decidir_entrada(state: AgentState) -> str:
    """Verifica se existe uma solicitação aguardando confirmação."""

    if state.get("aguardando_confirmacao"):
        return "confirmar"

    return "agente"


def decidir_proximo_passo(state: AgentState) -> str:
    """Decide qual etapa será executada."""

    if state.get("iteracoes", 0) >= LIMITE_ITERACOES:
        return "limite"

    ultima_mensagem = state["messages"][-1]

    chamadas = getattr(
        ultima_mensagem,
        "tool_calls",
        []
    )

    if not chamadas:
        return "finalizar"

    if any(
        chamada["name"] == "solicitar_inclusao"
        for chamada in chamadas
    ):
        return "validar"

    return "ferramentas"


# ============================================================
# 12. CONSTRUÇÃO DO LANGGRAPH
# ============================================================

builder = StateGraph(AgentState)

builder.add_node("agente", agente_node)
builder.add_node("ferramentas", ferramentas_node)
builder.add_node("atualizar_estado", atualizar_estado_node)
builder.add_node("validar", validar_node)
builder.add_node("confirmar", confirmar_node)
builder.add_node("finalizar", finalizar_node)
builder.add_node("limite", limite_iteracoes_node)

builder.add_conditional_edges(
    START,
    decidir_entrada,
    {
        "agente": "agente",
        "confirmar": "confirmar"
    }
)

builder.add_conditional_edges(
    "agente",
    decidir_proximo_passo,
    {
        "ferramentas": "ferramentas",
        "validar": "validar",
        "finalizar": "finalizar",
        "limite": "limite"
    }
)

builder.add_edge("ferramentas", "atualizar_estado")
builder.add_edge("atualizar_estado", "agente")

builder.add_edge("validar", END)
builder.add_edge("confirmar", END)
builder.add_edge("finalizar", END)
builder.add_edge("limite", END)


# ============================================================
# 13. COMPILAÇÃO
# ============================================================

grafo = builder.compile()

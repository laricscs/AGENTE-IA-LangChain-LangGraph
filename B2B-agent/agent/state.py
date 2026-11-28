
from typing import Annotated, Any, Optional, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    """
    Armazena o histórico da conversa e os dados operacionais
    utilizados pelo agente durante o atendimento.
    """

    # Histórico da conversa
    messages: Annotated[list[Any], add_messages]

    # Dados da empresa
    nome_empresa: Optional[str]
    empresa_id: Optional[int]
    empresas_encontradas: list[dict]

    # Dados da assinatura
    assinatura_id: Optional[int]
    assinaturas_encontradas: list[dict]
    plano: Optional[str]
    status_assinatura: Optional[str]
    saldo_atual: Optional[int]

    # Dados da solicitação
    creditos_solicitados: Optional[int]
    motivo: Optional[str]

    # Controle das validações
    validacao_aprovada: bool
    mensagem_validacao: Optional[str]

    # Controle da confirmação
    aguardando_confirmacao: bool

    # Controle da operação
    operacao_executada: bool

    # Controle do processamento
    iteracoes: int
    resultado: Optional[str]

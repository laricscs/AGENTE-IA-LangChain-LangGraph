
import os

import httpx
from dotenv import load_dotenv
from langchain.tools import tool
from pydantic import BaseModel, Field


# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()


# Endereço-base da API SaaS
SAAS_API_BASE_URL = os.getenv("SAAS_API_BASE_URL")


class BuscarEmpresaInput(BaseModel):
    """Dados necessários para pesquisar uma empresa."""

    nome: str = Field(
        description="Nome fantasia ou parte do nome da empresa que será pesquisada."
    )


@tool(args_schema=BuscarEmpresaInput)
def buscar_empresa(nome: str) -> list[dict] | dict:
    """
    Pesquisa empresas pelo nome fantasia na API SaaS.

    Retorna uma lista com as empresas encontradas,
    incluindo seus identificadores.
    """

    # Verifica se o nome foi informado corretamente
    nome = nome.strip()

    if not nome:
        return {"erro": "O nome da empresa não pode estar vazio."}

    try:
        # Realiza a requisição GET para a API SaaS
        resposta = httpx.get(
            f"{SAAS_API_BASE_URL}/empresas",
            params={"nome": nome},
            timeout=10.0
        )

        # Verifica se a API retornou algum erro HTTP
        resposta.raise_for_status()

        # Converte a resposta JSON em dados Python
        empresas = resposta.json()

        return empresas

    except httpx.TimeoutException:
        return {"erro": "A API SaaS demorou demais para responder."}

    except httpx.HTTPStatusError as erro:
        return {
            "erro": "A API SaaS retornou um erro.",
            "status_code": erro.response.status_code
        }

    except httpx.RequestError:
        return {"erro": "Não foi possível conectar à API SaaS."}



class ConsultarAssinaturaInput(BaseModel):
    """Dados necessários para consultar as assinaturas de uma empresa."""

    empresa_id: int = Field(
        gt=0,
        description="Identificador único da empresa no sistema SaaS."
    )


@tool(args_schema=ConsultarAssinaturaInput)
def consultar_assinatura(empresa_id: int) -> list[dict] | dict:
    """
    Consulta todas as assinaturas vinculadas a uma empresa.

    Retorna o identificador, plano, status e saldo de créditos
    de cada assinatura encontrada.
    """

    try:
        # Consulta as assinaturas da empresa pela API SaaS
        resposta = httpx.get(
            f"{SAAS_API_BASE_URL}/assinaturas/{empresa_id}",
            timeout=10.0
        )

        # Verifica se ocorreu algum erro HTTP
        resposta.raise_for_status()

        # Converte o JSON retornado em dados Python
        assinaturas = resposta.json()

        return assinaturas

    except httpx.TimeoutException:
        return {"erro": "A API SaaS demorou demais para responder."}

    except httpx.HTTPStatusError as erro:
        return {
            "erro": "Não foi possível consultar as assinaturas.",
            "status_code": erro.response.status_code,
            "detalhes": erro.response.text
        }

    except httpx.RequestError:
        return {"erro": "Não foi possível conectar à API SaaS."}



class IncluirCreditosInput(BaseModel):
    """Dados necessários para adicionar créditos a uma assinatura."""

    assinatura_id: int = Field(
        gt=0,
        description="Identificador da assinatura que receberá os créditos."
    )

    quantidade: int = Field(
        gt=0,
        le=3000,
        description="Quantidade de créditos a adicionar. O limite é 3000 por operação."
    )

    motivo: str = Field(
        min_length=3,
        description="Justificativa para a inclusão dos créditos."
    )


@tool(args_schema=IncluirCreditosInput)
def incluir_creditos(
    assinatura_id: int,
    quantidade: int,
    motivo: str
) -> dict:
    """
    Adiciona créditos à assinatura de uma empresa na API SaaS.

    A assinatura precisa estar ativa.
    O limite máximo permitido é de 3000 créditos por operação.
    """

    # Remove espaços desnecessários no início e no final do motivo
    motivo = motivo.strip()

    if len(motivo) < 3:
        return {"erro": "O motivo precisa ter pelo menos 3 caracteres."}

    try:
        # Envia a requisição POST para adicionar os créditos
        resposta = httpx.post(
            f"{SAAS_API_BASE_URL}/assinaturas/{assinatura_id}/creditos",
            json={
                "quantidade": quantidade,
                "motivo": motivo
            },
            timeout=10.0
        )

        # Verifica se a API retornou algum erro HTTP
        resposta.raise_for_status()

        # Retorna os dados atualizados da assinatura
        return resposta.json()

    except httpx.TimeoutException:
        return {
            "erro": "A API demorou demais para responder. Não é possível confirmar se a operação foi concluída."
        }

    except httpx.HTTPStatusError as erro:
        return {
            "erro": "A API SaaS recusou a operação.",
            "status_code": erro.response.status_code,
            "detalhes": erro.response.text
        }

    except httpx.RequestError:
        return {
            "erro": "Não foi possível conectar à API SaaS."
        }

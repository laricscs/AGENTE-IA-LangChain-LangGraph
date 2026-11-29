
def validar_inclusao_creditos(
    empresas_encontradas: list[dict],
    assinaturas_encontradas: list[dict],
    assinatura_id: int | None,
    creditos_solicitados: int | None,
    motivo: str | None
) -> dict:
    """
    Valida se uma solicitação de inclusão de créditos
    atende às regras de negócio.
    """

    # 1. Verifica se foi encontrada exatamente uma empresa
    if len(empresas_encontradas) == 0:
        return {
            "valido": False,
            "mensagem": "Nenhuma empresa foi encontrada."
        }

    if len(empresas_encontradas) > 1:
        return {
            "valido": False,
            "mensagem": "Existem várias empresas correspondentes. É necessário escolher uma."
        }

    # 2. Verifica se existe uma assinatura
    if len(assinaturas_encontradas) == 0:
        return {
            "valido": False,
            "mensagem": "A empresa não possui assinaturas cadastradas."
        }

    # 3. Verifica se a assinatura foi identificada
    assinatura_selecionada = [
        assinatura
        for assinatura in assinaturas_encontradas
        if assinatura.get("id") == assinatura_id
    ]

    if len(assinatura_selecionada) != 1:
        return {
            "valido": False,
            "mensagem": "A assinatura não foi identificada corretamente."
        }

    assinatura = assinatura_selecionada[0]

    # 4. Verifica se a assinatura está ativa
    if assinatura.get("status") != "ATIVA":
        return {
            "valido": False,
            "mensagem": "Não é possível incluir créditos em uma assinatura inativa."
        }

    # 5. Verifica a quantidade solicitada
    if (
        not isinstance(creditos_solicitados, int)
        or isinstance(creditos_solicitados, bool)
        or creditos_solicitados <= 0
        or creditos_solicitados > 3000
    ):
        return {
            "valido": False,
            "mensagem": "A quantidade deve estar entre 1 e 3.000 créditos."
        }

    # 6. Verifica o motivo
    if not motivo or len(motivo.strip()) < 3:
        return {
            "valido": False,
            "mensagem": "Informe um motivo com pelo menos 3 caracteres."
        }

    # Todas as validações foram aprovadas
    return {
        "valido": True,
        "mensagem": "Solicitação validada. A inclusão de créditos pode prosseguir."
    }

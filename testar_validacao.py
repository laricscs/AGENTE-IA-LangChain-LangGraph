
from agent.validation import validar_inclusao_creditos


# Dados fictícios para os testes
empresas = [
    {"id": 1, "nome_fantasia": "Logística Sul"}
]

assinaturas = [
    {
        "id": 10,
        "empresa_id": 1,
        "plano": "STARTER",
        "status": "ATIVA",
        "saldo_creditos_api": 2700
    }
]


# Cenário 1: solicitação válida
resultado = validar_inclusao_creditos(
    empresas_encontradas=empresas,
    assinaturas_encontradas=assinaturas,
    assinatura_id=10,
    creditos_solicitados=1500,
    motivo="Créditos adicionais para operação"
)

print("CENÁRIO 1 - Solicitação válida:")
print(resultado)


# Cenário 2: assinatura inativa
assinatura_inativa = [
    {
        "id": 11,
        "empresa_id": 2,
        "plano": "PRO",
        "status": "INATIVA",
        "saldo_creditos_api": 300
    }
]

resultado = validar_inclusao_creditos(
    empresas_encontradas=empresas,
    assinaturas_encontradas=assinatura_inativa,
    assinatura_id=11,
    creditos_solicitados=100,
    motivo="Créditos adicionais"
)

print("\nCENÁRIO 2 - Assinatura inativa:")
print(resultado)


# Cenário 3: quantidade acima do limite
resultado = validar_inclusao_creditos(
    empresas_encontradas=empresas,
    assinaturas_encontradas=assinaturas,
    assinatura_id=10,
    creditos_solicitados=5000,
    motivo="Créditos adicionais"
)

print("\nCENÁRIO 3 - Limite excedido:")
print(resultado)


# Cenário 4: empresas ambíguas
empresas_ambiguas = [
    {"id": 3, "nome_fantasia": "Alpha Varejo Brasil"},
    {"id": 4, "nome_fantasia": "Alpha Cloud Sistemas"}
]

resultado = validar_inclusao_creditos(
    empresas_encontradas=empresas_ambiguas,
    assinaturas_encontradas=[],
    assinatura_id=None,
    creditos_solicitados=100,
    motivo="Créditos adicionais"
)

print("\nCENÁRIO 4 - Empresas ambíguas:")
print(resultado)

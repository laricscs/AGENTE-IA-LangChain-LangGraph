
from agent.graph import grafo


# Gera o diagrama do grafo no formato PNG
png_bytes = grafo.get_graph().draw_mermaid_png()


# Salva a imagem no diretório do projeto
with open("grafo_b2b.png", "wb") as arquivo:
    arquivo.write(png_bytes)


print("Diagrama salvo com sucesso em grafo_b2b.png")

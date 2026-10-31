# Roadmap

<!-- project-docs: só pendências; aprovado é apagado. Ordem = prioridade. Próximo ID: R-007 -->

## Em teste

### R-004 Camadas 2D por collection
1. No Logo em 3D.blend, criar uma collection "Logo" e arrastar para dentro dela Collection 1, Frente do Rosto, Atrás do Rosto e Atrás.
2. Na aba Collection Properties da Logo, ligar 2D Layers: o painel lista as pastas e peças de cima (frente) para baixo; o Location Z das peças vai a 0 e o Delta Location Z sobe de 2 em 2 mm. O Plane.024 passa para a frente da barriga, porque está em Frente do Rosto: arrastá-lo no Outliner para Atrás do Rosto devolve a barriga.
3. Arrastar a pasta Atrás para cima de Frente do Rosto no Outliner: o corpo passa para a frente do rosto. Ctrl+Z desfaz.
4. Shift+A > Plane com a pasta Frente do Rosto ativa: o plane nasce na frente de tudo da pasta.
5. Num plane do rosto, Edit Mode, selecionar uma face e P > Selection: a peça nova fica logo na frente da original. Shift+D num objeto: a cópia fica logo na frente.
6. Trocar New Objects para Behind e repetir 4 e 5: tudo nasce atrás. Salvar, fechar e reabrir: a ordem e a configuração continuam.
7. Ctrl+Z depois de um P ou Shift+D: a peça some e a ordem das outras volta como estava.
8. No filtro do Outliner, desligar Sort Alphabetically: os objetos de cada pasta aparecem na ordem da pilha, de cima (frente) para baixo.
9. No painel 2D Layers, a árvore (igual à das Bone Collections) mostra pastas (com ícone de pasta) e objetos de cima (frente) para baixo. Clicar num objeto da árvore o seleciona; selecionar um objeto na vista destaca a linha dele.
10. Arrastar um objeto na árvore para cima ou para baixo, ou para dentro de outra pasta: o Z muda junto e o Outliner acompanha. Arrastar uma pasta: a pasta inteira muda de profundidade e pode parar entre dois objetos (no Logo em 3D.blend, arrastar Cabeça para entre Asa Cartilagem e Corpo põe a cabeça na frente do corpo e atrás da asa); um objeto também pode ficar depois de uma pasta. O Outliner lista as pastas antes dos objetos, então essa mistura só aparece na árvore. Arrastar uma pasta para dentro de outra a aninha (no Outliner também). Pastas ocultas continuam ocultas. Ctrl+Z desfaz o arraste numa vez só.
11. Dar duplo clique num nome da árvore e renomear: o objeto (ou a collection) muda de nome.
12. As setas ▲▼ ao lado da árvore movem o objeto ativo uma camada; na borda de uma pasta, passam para a vizinha. Com uma pasta clicada na árvore, movem a pasta inteira um lugar; na borda da pasta de fora, a pasta sai dela.
13. No Outliner, soltar um objeto em cima de outro: ele vai para o lugar do outro, sem virar filho. Na árvore, soltar um objeto ou uma pasta em cima da linha de um objeto faz o mesmo.

### R-001 Spherical Bend no add-on
1. Num mesh plano, escolher Add Modifier > Fofuxo > Spherical Bend: o modificador aparece com Limit Radius em 700.
2. No Loja.blend, no modificador do objeto Nova Abóbada Geometry Nodes, trocar o node group pelo Spherical Bend do add-on e pôr Dome Height em 1: a abóbada fica igual à original com Flatten 0.
3. Pôr Dome Height em 0,5: só a parte curva achata; o topo fica no lugar e os pilares continuam indo até o piso.
4. Pôr Dome Height em 1,5: a parte curva fica mais alta.

### R-006 Sombra 2D, como a Drop Shadow do Illustrator
1. No Logo em 3D.blend, selecionar o texto DRAGON e escolher Add Modifier > Fofuxo > Shadow 2D: aparece uma sombra preta a 75%, 2 cm para a direita e 2 cm para baixo, logo atrás do contorno do Offset 2D. O modificador entra no fim da pilha, depois dos Offset 2D.
2. Mudar Offset X e Y: a sombra anda no plano do mundo. Girar o texto em Z: a sombra continua indo para o mesmo lado.
3. Mudar Color e Opacity: a sombra muda de cor e transparência; onde as peças do contorno se sobrepõem, a sombra não fica mais escura.
4. Render em Eevee com Render Samples em 256: a sombra sai lisa; com 16 amostras, sai granulada.
5. Pôr Blur Size em 3 cm: a borda da sombra esfuma para fora, sem degraus.
6. Em pt-BR, o painel mostra Desfoque, Distância Atrás, Cor e Opacidade.
7. Num objeto atrás do texto na pilha do 2D Layers, a sombra aparece por cima dele.

## Em andamento

## A fazer

### R-002 [ajuste] Atualizar README.md
Ajusta: README.md
Esperado: README.md com o mesmo conteúdo do README.pt-BR.md atual.

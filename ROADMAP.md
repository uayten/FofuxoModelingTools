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
9. No painel 2D Layers, a árvore (igual à das Bone Collections) mostra pastas e objetos de cima (frente) para baixo; dentro de cada pasta, os objetos vêm antes das subpastas. Clicar num objeto da árvore o seleciona; selecionar um objeto na vista destaca a linha dele.
10. Arrastar um objeto na árvore para cima ou para baixo, ou para dentro de outra pasta: o Z muda junto e o Outliner acompanha. Arrastar uma pasta: a pasta inteira muda de profundidade; arrastar uma pasta para dentro de outra a aninha (no Outliner também). Pastas ocultas continuam ocultas. Ctrl+Z desfaz o arraste numa vez só.
11. Dar duplo clique num nome da árvore e renomear: o objeto (ou a collection) muda de nome.
12. As setas ▲▼ ao lado da árvore movem o objeto ativo uma camada; na borda de uma pasta, passam para a vizinha.
13. No Outliner, soltar um objeto em cima de outro: ele vai para o lugar do outro, sem virar filho.

### R-001 Spherical Bend no add-on
1. Num mesh plano, escolher Add Modifier > Fofuxo > Spherical Bend: o modificador aparece com Limit Radius em 700.
2. No Loja.blend, no modificador do objeto Nova Abóbada Geometry Nodes, trocar o node group pelo Spherical Bend do add-on e pôr Dome Height em 1: a abóbada fica igual à original com Flatten 0.
3. Pôr Dome Height em 0,5: só a parte curva achata; o topo fica no lugar e os pilares continuam indo até o piso.
4. Pôr Dome Height em 1,5: a parte curva fica mais alta.

## Em andamento

## A fazer

### R-006 [feature] Sombra 2D, como a Drop Shadow do Illustrator
Esperado: uma sombra que é uma cópia do objeto deslocada para baixo e para a direita, ou para outra posição que eu escolher, imitando as sombras do Illustrator.
Em aberto: além da posição, quer cor, opacidade e desfoque como no Illustrator? A sombra fica logo atrás do objeto ou atrás de tudo na pilha do 2D Layers?


### R-002 [ajuste] Atualizar README.md
Ajusta: README.md
Esperado: README.md com o mesmo conteúdo do README.pt-BR.md atual.

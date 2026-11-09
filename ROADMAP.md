# Roadmap

<!-- project-docs: só pendências; aprovado é apagado. Ordem = prioridade. Próximo ID: R-016 -->

## Em teste

### R-015 Arabesque com perfil de 3 arestas
1. Abrir um arquivo com Arabesque: o modificador mostra Thickness e Height (Espessura e Altura em português), sem Crest, com os valores de antes (Width virou Thickness, Thickness virou Height).
2. O relevo tem três arestas por anel: as duas de fora no plano, a Thickness de distância, e a do meio na Height.
3. Thickness Group e Max Group Thickness continuam afinando a ponta pelos pesos, com o nome do grupo mantido.
4. Nas junções a malha continua inteira e só de quads.
5. O material do objeto (o primeiro slot) aparece no arabesco, também com o Subdivision depois.
6. Com o Subdivision depois, a crista do topo continua viva (Mean Crease 1 nas arestas do topo) e as laterais arredondam.

### R-014 Angle Mirror: modificador próprio, sem empty
1. O painel do Mirror do Blender não tem mais o subpainel Angle. Mirrors antigos com o empty continuam funcionando como antes.
2. Num mesh, Add Modifier > Fofuxo > Angle Mirror: o objeto espelha num plano a 45° em Z, sem criar empty.
3. Mudar Rotation (por exemplo Z em 30°) e ligar Y e Z: espelha nos três planos girados, como o Mirror com um empty na mesma rotação.
4. Com a malha cruzando o plano, ligar Bisect: some o que está atrás do plano e a face cortada fica com a borda no plano; Flip mantém o outro lado.
5. Com Merge ligado, os vértices no plano ficam soldados com a cópia; desligar Merge deixa as duas cópias soltas.
6. Ligar Clipping e, em Edit Mode, arrastar (G) um vértice do plano: ele só desliza no plano girado. Arrastar outro vértice contra o plano: ele para no plano, e volta a andar se o mouse voltar. Vale também para extrude (E) e edge slide.
7. Ctrl+Z depois de um movimento com clipping: volta ao estado anterior sem vértice atravessado. Desligar Clipping: os vértices atravessam livres.

### R-013 Align to World com arestas
1. O botão agora se chama Align to World e aparece também no menu Edge (Ctrl+E).
2. Em modo de seleção de aresta, selecionar uma aresta que deveria ficar reta e rodar: a malha gira e a aresta fica ao longo do eixo do mundo mais próximo.
3. Selecionar outra aresta, a 90° da primeira, e rodar de novo: o objeto fica todo alinhado.
4. Em modo vértice, selecionar só os dois vértices de uma aresta: funciona como aresta. Com uma face selecionada, continua alinhando pela face.
5. No menu do botão direito, Align to World fica logo depois dos itens do Blender, acima do Quick Origin e de outros add-ons.

### R-009 Clip 2D segue o Z do Target
1. No Logo em 3D.blend, com um plane com Clip 2D e Target no Rosto: o recorte aparece logo na frente do Rosto, mesmo com o plane em outro lugar da pilha do 2D Layers.
2. Arrastar o Rosto para outro lugar na árvore do 2D Layers: o recorte vai junto.
3. Aumentar Front Distance acima do Step do 2D Layers (2 mm): o recorte passa para a frente da peça seguinte.
4. Limpar o Target: o plane volta inteiro, na própria altura.

### R-001 Spherical Bend no add-on
1. Num mesh plano, escolher Add Modifier > Fofuxo > Spherical Bend: o modificador aparece com Limit Radius em 700.
2. No Loja.blend, no modificador do objeto Nova Abóbada Geometry Nodes, trocar o node group pelo Spherical Bend do add-on e pôr Dome Height em 1: a abóbada fica igual à original com Flatten 0.
3. Pôr Dome Height em 0,5: só a parte curva achata; o topo fica no lugar e os pilares continuam indo até o piso.
4. Pôr Dome Height em 1,5: a parte curva fica mais alta.

### R-011 Swap Rig: roupa de um rig MetaHuman para outro
1. No Roupas.blend, apagar do SKM_Miller_Watch_LOD0 o Armature extra com o rig do corpo (sobra da versão modificador) e renomear o "Swap Rig" de volta, se quiser.
2. Selecionar o rig SKM_Miller_T_Shirt, aba Armature: o painel Swap Rig tem uma checkbox no cabeçalho. Escolher o rig do corpo em New Rig e ligar a checkbox: os ossos vão para os ossos do rig novo, inclusive os auxiliares, e a camiseta vai junto. Desligar: o rig volta ao repouso e a camiseta ao que era.
3. Em Pose Mode, arrastar Strength de 0 a 1: os ossos andam do repouso até o rig novo (no teste, 0,5 encaixou melhor que 1).
4. Desligar Move Helper Bones: wrist_outer_l, wrist_inner_l, thumb_01_side_out_l e os auxiliares do peito acompanham o pai em vez de ir para o lugar.
5. Apply: todas as malhas deformadas pelo rig antigo ficam como estavam na tela, filhas do rig do corpo, com o Armature apontando para ele e os pesos originais; a checkbox desliga.

## Em andamento

## A fazer

### R-002 [ajuste] Atualizar README.md
Ajusta: README.md
Esperado: README.md com o mesmo conteúdo do README.pt-BR.md atual.

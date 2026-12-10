# Roadmap

<!-- project-docs: só pendências; aprovado é apagado. Ordem = prioridade. Próximo ID: R-023 -->

## Em teste

### R-021 Aplicar modificador em malha com shape keys
Substitui o add-on legado "Apply modifier for object with shape keys".
1. Numa malha com shape keys, Ctrl+A com o mouse em cima do painel de um modificador (aba Modifiers): aplica esse modificador, mesmo que não seja o ativo, em todas as shape keys. Numa malha sem shape keys, o mesmo Ctrl+A faz o Apply normal do Blender.
2. Na viewport, Ctrl+A (ou Object > Apply): o menu não tem mais a entrada Modifiers with Shape Keys.
3. Numa malha com Mirror e Subdivision, Ctrl+A no painel do Mirror e depois no do Subdivision: cada um some da pilha, os outros ficam, e cada shape key mostra a forma certa com os modificadores aplicados.
4. As shape keys mantêm nome, valor, Min/Max, Vertex Group, Relative To e mute; drivers e keyframes dos valores continuam funcionando.
5. Num modificador que junta vértices diferentes em cada shape key (Weld, Decimate): mensagem de erro e nada muda.
6. Ctrl+Z volta tudo como estava.

### R-019 2D Layers com a ordem do Outliner e parent
1. Abrir o Logo em 3D.blend: o Outliner mostra a pilha como antes (pastas e objetos misturados, de cima = frente), nenhuma peça muda de altura, e o painel 2D Layers não tem mais a árvore.
2. Arrastar um objeto para outro lugar no Outliner, inclusive entre duas pastas: a peça muda de camada na hora. Arrastar uma pasta para o meio dos objetos: as peças dela vão junto.
3. Na cabeça do dragão, selecionar olhos, boca e chifres e, por último, a cabeça, e dar Ctrl+P > Object: nada muda de altura; no Outliner eles aparecem embaixo da cabeça, e os que estavam atrás dela ficam com Behind Parent (no painel, com um deles ativo).
4. Girar e mover só a cabeça: tudo vai junto, cada peça na própria camada.
5. Arrastar um filho para cima ou para baixo entre os irmãos no Outliner: a camada muda. Ligar e desligar Behind Parent: ele passa para trás e para a frente da cabeça.
6. Setas ▲▼ do painel num filho: ele anda entre os irmãos e, na ponta, atravessa a cabeça. Num objeto na ponta de uma pasta: ele sai da pasta, ao lado dela.
7. Alt+P > Clear and Keep Transformation num olho: ele volta a ficar solto, logo na frente do bloco da cabeça, sem mudar de altura.
8. Shift+D num olho: a cópia aparece embaixo da cabeça, logo na frente do original. Shift+A de um objeto novo: entra na frente de tudo (New Objects In Front).
9. Soltar um objeto em cima de outro no Outliner: vira filho dele (não mais "mover para junto").
10. Ctrl+A > Location numa peça solta, num filho e numa cabeça com filhos: nada muda de altura nem de lugar na pilha, e depois as setas ▲▼ ainda mudam a camada certinho.
11. Peças que um Apply Location antigo tirou da camada (no Logo, Corpo.001, Asa Estrutura.001 e Asa Cartilagem.001): clicar na collection Scene 2D e em Fix Layers, no painel 2D Layers: cada uma volta para a própria camada, sem sair do lugar em X e Y; Cube e Brilho no Olhar, que têm volume, ficam como estão.
12. Na aba Collection, com um filho ativo (no Logo, o aInterno da Boca, embaixo do Rosto): o painel 2D Layers mostra a linha dele com ▲▼ e Behind Parent. Arrastar no Outliner esse filho, que está com Behind Parent, para o topo dos irmãos: ele fica lá, na frente de todos, e o Behind Parent desliga sozinho. Arrastar um filho da frente (Língua) para baixo dos que estão com Behind Parent: ele passa para trás do Rosto e o Behind Parent liga.

### R-018 Center Circle
1. Num cilindro em pé com vários loops tortos (cada um puxado para um lado), pôr o 3D cursor num ponto qualquer, selecionar os loops com Alt+Shift+clique e escolher Center Circle no menu do botão direito: visto de cima, todos os loops ficam centrados no cursor, sem mudar de forma, e cada um mantém a altura que tinha.
2. Com um loop só selecionado, ligar também o Z em Axes, no painel que aparece no canto (Adjust Last Operation): o centro do loop cai exatamente no cursor, inclusive na altura.
3. Trocar Target para Origin: os loops se alinham à origem do objeto em vez do cursor.
4. Com o objeto girado, trocar Orientation para Local: o alinhamento segue os eixos do objeto, não os do mundo.
5. Fazer o mesmo num loop com os vértices espaçados de forma desigual (Circle com Regular desligado): o centro do círculo cai no cursor, não um ponto deslocado para o lado onde há mais vértices.

### R-017 Merge Collection com collections excluídas
1. Abrir um arquivo que já tem Merge Collection: o modificador continua com a mesma collection e a mesma malha, e ganha o painel Exclude com quatro campos (1 a 4) vazios.
2. Pôr uma sub-collection no campo 1: os objetos dela e das sub-collections dela somem da malha juntada; o resto fica no mesmo lugar.
3. Usar mais de um campo ao mesmo tempo: some tudo o que está em qualquer uma das collections escolhidas.
4. Um objeto que está numa collection excluída e também numa que fica (Ctrl+L, Link to Collection) sai da malha.
5. Mexer num objeto de uma collection que fica (mover, editar, modificador): a malha juntada acompanha, como antes.

### R-016 Circle com vértice fixo
1. Num cilindro com vários loops cortados, selecionar os loops com Alt+Shift+clique, Shift+clicar por último num vértice de um deles e escolher Circle no menu do botão direito: o vértice clicado não sai do lugar, cada loop vira um círculo do tamanho dele e os círculos se encaixam, com as colunas de vértices no mesmo lugar.
2. Fazer o mesmo com o último vértice no meio do modelo (X 0, visto em View > Sidebar, aba Item): depois do Circle ele continua exatamente em X 0, e os vértices da mesma coluna nos outros loops também.
3. Em modo aresta, selecionar os loops com Alt+Shift+clique e usar o Circle: fica parado o vértice mais perto do meio do modelo (X 0) no último loop clicado. Dizer se essa escolha serve.
4. Em modo vértice, com o cilindro todo selecionado (inclusive as tampas): todos os loops viram círculos, sem mexer nas tampas além da borda.
5. No painel Adjust Last Operation, desligar Regular: os vértices ficam no ângulo em que estavam em vez de igualmente espaçados.
6. O Circle também aparece no menu Edge, abaixo do Align to World.
7. Num objeto feito de uma fatia com mirrors (como a Parte de Baixo da Lanterna, com os dois Angle Mirror e o Mirror), selecionar só as arestas de um anel da fatia, de uma ponta à outra, e usar o Circle: com os modificadores ligados, o anel inteiro vira um círculo perfeito, a ponta do meio do modelo (X 0) fica parada e a outra desliza no plano do Angle Mirror, sem abrir fresta.
8. Fazer o mesmo num meio círculo com um Mirror X só (as duas pontas em X 0): o círculo completo fecha perfeito e as duas pontas continuam em X 0.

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
6. O botão Clipping não fica mais cinza (também num arquivo antigo, ao abrir). Ligar Clipping e, em Edit Mode, arrastar (G) um vértice do plano: ele só desliza no plano girado. Arrastar outro vértice contra o plano: ele para no plano, e volta a andar se o mouse voltar. Vale também para extrude (E) e edge slide.
7. Ctrl+Z depois de um movimento com clipping: volta ao estado anterior sem vértice atravessado. Desligar Clipping: os vértices atravessam livres.

### R-013 Align to World com arestas
1. O botão agora se chama Align to World e aparece também no menu Edge (Ctrl+E).
2. Em modo de seleção de aresta, selecionar uma aresta que deveria ficar reta e rodar: a malha gira e a aresta fica ao longo do eixo do mundo mais próximo.
3. Selecionar outra aresta, a 90° da primeira, e rodar de novo: o objeto fica todo alinhado.
4. Em modo vértice, selecionar só os dois vértices de uma aresta: funciona como aresta. Com uma face selecionada, continua alinhando pela face.
5. No menu do botão direito, Align to World fica logo depois dos itens do Blender, acima do Quick Origin e de outros add-ons.

### R-009 Clip 2D segue o Z do Target
1. No Logo em 3D.blend, com um plane com Clip 2D e Target no Rosto: o recorte aparece logo na frente do Rosto, mesmo com o plane em outro lugar da pilha do 2D Layers.
2. Arrastar o Rosto para outro lugar no Outliner: o recorte vai junto.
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

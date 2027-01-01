# Decisões

<!-- project-docs: só o que vale agora. Próximo ID: D-020 · Próximo fato: F-026 -->

## Decisões

### D-001 Formato de extensão do Blender 4.2+
Decisão: o add-on é uma extensão (`fofuxo_modeling_tools/blender_manifest.toml`, id `fofuxo_modeling_tools`, mínimo 4.2), distribuída como zip gerado por `blender --command extension build`. Licença GPL-3.0-or-later.
Por quê: é o formato atual do Blender e o que o usuário instala arrastando o zip.
Origem: sugestão da IA aceita

### D-002 Nomes em inglês com tradução pt-BR registrada
Decisão: nomes de sockets, painéis e operadores ficam em inglês no código; o add-on registra traduções pt_BR (`bpy.app.translations`) para os que o Blender não traduz sozinho.
Por quê: o usuário usa o Blender em português e quer os nomes certos no painel; o código segue em inglês.
Origem: usuário (nomes dos painéis e opções); tradução registrada: sugestão da IA aceita
Afeta: arabesque.py (`TRANSLATIONS`)

### D-003 Modificadores no submenu Add Modifier > Fofuxo
Decisão: os operadores que adicionam modificadores ficam num submenu Fofuxo no fim do Add Modifier, nada no painel N.
Por quê: o usuário não achou os itens no fim de Generate e recusou a aba no painel N.
Origem: usuário

### D-004 Mirror a 45° é um modificador Geometry Nodes próprio
Decisão: modificador "Angle Mirror" no submenu Fofuxo, com X/Y/Z, Rotation (padrão 45° em Z), Bisect, Flip, Merge e Merge Distance; os planos passam pela origem do objeto. Bisect manda só as faces que cruzam o plano para um Mesh Boolean Exact contra uma caixa, e apaga as faces da caixa; Merge solda só os vértices a menos de Merge Distance / 2 do plano. Clipping é um input que o node group ignora: um handler de depsgraph_update_post, em Edit Mode, guarda a distância de cada vértice a cada plano enquanto nenhum transform roda (`window.modal_operators`) e, a cada atualização, põe no plano o vértice que estava nele (até Merge Distance / 2) ou que o atravessou, como o Clipping nativo.
Por quê: o usuário não quer o empty que o subpainel no Mirror nativo criava, e quer o modificador ao lado dos outros do add-on.
Origem: usuário
Não escolhido: subpainel "Angle" no Mirror nativo com empty oculto - substituído a pedido; Bisect deslizando os vértices até o plano - perde faces nos cantos; solver Float - erra o corte em alguns casos (F-018); Clipping nativo - o transform do Blender só olha modificadores Mirror.

### D-005 Node groups versionados e atualizados ao abrir o arquivo
Decisão: cada node group do add-on leva uma custom property com o número da versão; ao abrir o arquivo (load_post) ou ativar o add-on (timer), o grupo antigo é atualizado no lugar, e os valores dos modificadores são levados pelo nome do input (`RENAMED_INPUTS` para renomeados).
Por quê: o grupo fica salvo no .blend; sem isso, reinstalar o add-on não mudava nada no arquivo do usuário.
Origem: sugestão da IA aceita
Afeta: CLAUDE.md

### D-006 Merge Collection em espaço Original
Decisão: Collection Info em Original: a collection entra como está em volta da origem do mundo, sem rotação, e acompanha posição, rotação e escala do objeto com o modificador.
Por quê: o usuário quer exportar a collection como um objeto que ele posiciona.
Origem: usuário
Não escolhido: Relative - deixava a malha onde os objetos estão no mundo, ignorando o suporte.

### D-007 Spherical Bend vem do Loja.blend, com Dome Height
Decisão: os node groups vão em `assets/spherical_bend.blend`, tirados do grupo do Loja.blend; Flatten e Crown viraram Dome Height (scale Z só da parte curva, arco virando elipse com a casca pela normal); Limit Radius começa em 700.
Por quê: o Flatten fazia um arco de dois raios, não o achatamento que o usuário quer.
Origem: usuário (Dome Height, 700); topo fixo no achatamento: escolha da IA, ainda sem resposta do usuário

### D-008 Arabesque: gaiola aberta só de quads, um anel por vértice
Decisão: cada vértice do esqueleto vira um anel do perfil de 3 pontos: os dois de fora no plano, a Thickness de distância, e o do meio na Height; sem suavização, sem tampas, sem face de trás, sem Boolean, sem bevel; as arestas do topo (do ponto do meio) saem sempre com Mean Crease 1, e as outras sem crease; Subdivision fica fora, por conta do usuário.
Por quê: o usuário põe o Subdivision antes ou depois; triângulos e malha fechada quebravam o Subdivision.
Origem: usuário (crease no topo pedido em 2026-11-08)
Não escolhido: Catmull-Rom reamostrado - parecia subdivisão; Mesh Boolean Union - triângulos e malha fechada.

### D-009 Arabesque: grupos por nome digitado e solda nas junções
Decisão: Stem Group e Width Group são inputs de texto com o nome do vertex group. O segmento principal (arestas entre vértices do Stem Group) é uma spline contínua; em toda junção os anéis das extensões são soldados num anel âncora (o do segmento principal, ou o da extensão de menor índice), achado por Sample Nearest num "espaço de chave".
Por quê: o ícone de atributo confundiu o usuário (grupo foi parar no input errado); a malha precisa sair inteira.
Origem: usuário (segmento marcado, conectar); texto e âncora: sugestão da IA aceita
Afeta: arabesque.py (`build_weld`)

### D-010 Arabesque: Grupo de Largura sobrescreve a largura
Decisão: peso acima de 0 dá espessura = peso × Max Group Thickness; peso 0 (ou fora do grupo) usa Thickness. Abaixo de Thickness a altura cai junto (peso mínimo vira ponto); acima, fica em Height. Painéis: Main Stem (Stem Group, Thickness, Height) e Connected Branches (Connect to Stem, Thickness Group, Max Group Thickness).
Por quê: o usuário quer controlar a largura pintando pesos, como weight paint de bones.
Origem: usuário
Não escolhido: afinamento automático das pontas e folhas por ângulo - removidos pelo usuário.

### D-011 Offset 2D: contorno com cantos em esquadria
Decisão: o contorno é a forma mais uma faixa da largura do Offset ao longo da borda, com os cantos em esquadria limitados a 4 × Offset. Não há cantos redondos: o usuário removeu o Round porque pesava demais; para arredondar, um Subdivision depois do modificador. Fica Behind Distance abaixo da forma (-Z local); Offset e Behind Distance em unidades do mundo. Só cresce, não encolhe. Padrão: Offset 0,7 cm. Width Group é um input de texto, como no Arabesque: o peso multiplica o Offset em cada vértice de borda; peso 0 ou fora do grupo fica sem borda; vazio ou nome inexistente dá o Offset inteiro. No modificador, o Width Group fica escondido e aparece num subpainel do add-on (sem cabeçalho, abaixo do Manage) com a busca de vertex groups, porque input de texto não tem busca; o subpainel não dá para pôr acima do Manage, que o modificador desenha dentro do próprio painel. Crease na borda da forma não passa para dentro do contorno, onde a borda vira aresta interna e prenderia o Subdivision (pedido em 2026-12-10).
Por quê: vista de cima, a sobreposição é exatamente a forma crescida, sem tratar cantos côncavos nem autointerseção; o uso é o contorno da logo.
Origem: sugestão da IA aceita (pedido do usuário: Offset 2D)
A faixa é soldada à forma (Merge by Distance) e tem as faces viradas para o mesmo lado dela, para um Subdivision depois do modificador alisar o contorno inteiro.
Offset 2D e Shadow 2D se ignoram, em qualquer ordem, e da frente para trás fica forma, sombra, contorno (pedido do usuário). Com um Shadow 2D antes, a sombra (faces com `fofuxo_part` de sombra) não ganha contorno e não se mexe; o contorno vai Behind Distance atrás dela.
Não escolhido: Boolean para um polígono limpo - mais pesado e sem ganho visual.

### D-012 2D Layers: a pilha é a ordem do Outliner
Decisão: uma collection com 2D Layers é a raiz; as filhas são pastas. A pilha é o que o Outliner mostra com a ordenação Custom (F-022), de cima (frente) para baixo: pastas e objetos misturados; índices iguais desempatam pelo nome, como no Outliner. O add-on só renumera (0, 1, 2...) a lista cuja ordem ele mudou; as outras ficam com o Outliner, que renumera o que mostra ao redesenhar e grava 0 no alvo de modificador (F-023). O parent é de verdade (Ctrl+P, soltar em cima no Outliner): o parent e os filhos da mesma collection formam um bloco, com os filhos na frente do parent, na ordem deles, e os com Behind Parent logo atrás dele. Cada filho tem a própria camada; o Delta Z dele é calculado para cair na camada mesmo sob o transform do parent, e girar ou mover o parent leva o bloco. A camada vai no Delta Location Z, a Step (2 mm) da vizinha. A raiz guarda a pilha da última passada (`object_order`: objeto, collection, parent). Objeto novo entra na frente ou atrás (New Objects, padrão In Front); cópia (P, Shift+D) entra junto da origem, achada pela propriedade `fofuxo_layer_uid` (session_uid), que a cópia herda. Objeto que trocou de collection ou de parent sem lugar no Outliner (Ctrl+P, Alt+P e M deixam o índice em -1) mantém o lugar na pilha, e o filho novo que estava atrás do parent ganha Behind Parent. O painel tem Step, New Objects e, para o objeto ativo, setas ▲▼ (um lugar entre os vizinhos; o filho na ponta atravessa o parent, o objeto na ponta da pasta sai dela) e Behind Parent. Um timer de 0,25 s cobre o arrastar do Outliner. Arquivos da versão anterior migram na primeira passada, sem mudar nenhuma altura, e perdem o node group oculto da árvore antiga. Precisa do Blender 5.3.
Por quê: o usuário quer reordenar arrastando no Outliner, sem pensar no Z, e agrupar peças (olhos, chifres, boca na cabeça) para mover e girar juntas. O Outliner do 5.3 ordena à mão e guarda a ordem nos dados.
Origem: usuário (Outliner, pastas, regra de nascimento, P junto da origem, parent, tirar a árvore do painel, parent atrás dos filhos); Delta Z, uid, Behind Parent e o lugar mantido no Ctrl+P: sugestão da IA aceita
Não escolhido: soltar em cima vira mover (versão anterior, quando o Outliner não reordenava objetos); árvore própria no painel, num node group oculto - duplica o Outliner; parent na frente dos filhos - os olhos ficariam atrás da cabeça.

### D-013 Shadow 2D: cópia achatada, material Dithered
Decisão: a sombra é uma cópia da forma num plano só, Behind Distance abaixo do ponto mais baixo do objeto, deslocada por Offset (X, Y) no plano do mundo; Offset, Blur Size e Behind Distance em unidades do mundo. Cor e Opacity vão no atributo `fofuxo_shadow_color` e o desfoque em `fofuxo_shadow_fade` (1 dentro, 0 na borda de fora); o material Shadow 2D, criado pelo add-on, lê os dois, com smoothstep no fade, Emission misturado com Transparent, Render Method Dithered. Blur Size é uma faixa em esquadria só para fora: a sombra cresce Blur Size. Padrões do Illustrator: preto, 75%; Blur Size 0.
Com um Offset 2D antes, o contorno (faces com `fofuxo_part` de contorno) não faz sombra; a sombra fica Behind Distance abaixo da forma e o contorno recua o mesmo tanto, para continuar atrás dela (D-011).
Por quê: o usuário quer cor, opacidade e desfoque, e a sombra logo atrás do objeto; no mundo, as sombras de uma composição apontam todas para o mesmo lado. Achatada e Dithered, as peças sobrepostas do Offset 2D fazem uma sombra uniforme (F-011).
Origem: usuário (cor, opacidade, desfoque, logo atrás); plano único, mundo e material: sugestão da IA
Não escolhido: Blended - liso com poucas amostras, mas escurece as sobreposições; Boolean para unir as peças - pesado. Limite: Dithered pede ~256 amostras no Eevee; no Cycles, desfoque sobre peças sobrepostas sai manchado.

### D-014 Clip 2D: recorte por boolean, sem a borda e a sombra da peça
Decisão: o Clip 2D faz Intersect (Exact) do objeto com um prisma feito da forma achatada do Target, em vez de máscara no material, para o resultado continuar sendo malha com o próprio material. O resultado fica Front Distance acima do ponto mais alto do Target (+Z local, unidades do mundo, padrão 1 mm, negativo vai para trás), onde quer que o próprio objeto esteja em Z: a sombra acompanha a peça na pilha do 2D Layers, e o lugar dela na pilha não muda onde ela aparece. Sem Target, conta da altura do próprio objeto. Offset 2D e Shadow 2D marcam suas faces no atributo `fofuxo_part`, e o prisma as ignora; Include Outline devolve a borda. O prisma passa por um Union antes, porque as peças de uma borda se sobrepõem. Sem Target ou com Target sem faces, nada é cortado. Com dois objetos selecionados, o operador já preenche o Target.

### D-015 Mirror de lattice e curva Bézier: botões X/Y/Z que copiam o deslocamento
Decisão: botões X/Y/Z no tool header, no Edit Mode do lattice, guardados no próprio Lattice (`fofuxo_mirror`). A cada depsgraph update, o que mudou desde a última cópia das posições passa para os pontos opostos, escolhidos pelo lugar na grade. Copia o deslocamento, não a posição: ligar não faz nada pular e a assimetria que já existe continua. Pontos no plano de mirror não saem dele. Par com os dois lados selecionados não é tocado; com Proportional Editing, vale o selecionado e, sem nenhum selecionado, o que se moveu mais. Make Regular e Flip, que mexem em todos os pontos, ficam como estão.
Na curva Bézier (pedido em 2026-12-19), os mesmos botões, guardados na Curve: só splines Bézier; cada ponto vale três elementos (alça esquerda, ponto, alça direita). Sem grade, o par é achado pela posição antes da edição (tolerância 0,0001), como no mirror de malha: o ponto no reflexo do outro, e cada alça com a alça do par que está no reflexo dela, o que cobre spline única cruzando o plano e duas splines em direções quaisquer. A escrita é por foreach_set, que não recalcula as alças (pelo RNA, mexer numa alça Aligned gira a outra), seguida de uma atribuição RNA por spline que recalcula as Auto e Vector, porque as vizinhas do ponto oposto dependem de onde ele foi. O tipo de alça também passa para a alça oposta (pedido em 2026-12-19), antes do deslocamento: o transform troca Auto por Aligned na alça que gira, e a alça oposta, ainda Auto, seria recalculada por cima do que foi copiado. Tipo trocado nos dois lados de uma vez fica como está. Snap to Symmetry (pedido em 2026-12-19) nos menus Curve e Lattice do Edit Mode, com as opções do da malha (Direction, Threshold 5 cm, Factor 0,5, Center) e a mesma conta: o par selecionado vira a mistura do lado de origem com o reflexo do outro; o ponto que é par de si mesmo vai para o plano. Na curva, o Threshold vale para os pontos, e as alças seguem o par do ponto a qualquer distância (as duas juntas, cruzadas ou não, o que casar melhor), senão os pontos ficariam simétricos com as alças tortas. No lattice, o par vem da grade e o Threshold é conferido par a par. Depois do Snap, o mirror recomeça a contar dali, para não copiar o Snap para o outro lado. Módulo `edit_mirror.py` (antes `lattice_mirror.py`), o mesmo motor para os dois.
Por quê: o Blender não tem mirror em lattice, e o usuário quer o mesmo botão da modelagem.
Origem: usuário (o botão); o comportamento: sugestão da IA aceita
Não escolhido: parear lattice por posição, como o Select Mirror - erra em lattice deformado; copiar a posição - o ponto oposto pula no primeiro movimento.

### D-016 Weight Fit: Data Transfer de pesos lido num shape key da roupa
Decisão: um Data Transfer comum (Vertex Groups, Nearest Face Interpolated, todos para nome), depois do Armature, mais um painel na aba de modificadores com Base Shape e Fit Shape (botão que cria ou seleciona o shape key, que o Sculpt passa a editar, e põe o Fit Shape em 1 ou 0), um slider Strength (o valor do Fit Shape, com o pin do `show_only_shape_key` ao lado), Shrink to Source e Apply and Disable. Shrink to Source e Apply and Disable leem o Fit Shape inteiro, fixado só durante a operação, seja qual for o slider. O usuário encaixa a roupa no corpo no Fit Shape com os pincéis de sculpt; Shrink to Source puxa o Fit Shape como ele está até a pele (passos de 30% até a pele mais próxima, com o puxão alisado entre vizinhos): o que foi esculpido fica, e roupa já encostada não se mexe (rodar de novo move 95% dos vértices menos de 1 mm). Alisar as posições em vez do puxão fazia a roupa escorregar na pele a cada vez (mediana 5 mm) e apagava o que foi esculpido. Tudo funciona na pose atual do armature, para o ajuste fino com os braços abertos: Apply and Disable aplica numa cópia da roupa no Fit Shape e numa cópia da fonte, as duas posadas só pelos próprios Armature (sem Mask; o Armature entra mesmo desligado no viewport, senão a roupa sem pose era comparada ao corpo posado), e copia os pesos de volta por índice; Shrink to Source puxa a roupa posada e leva cada movimento ao repouso pelo crazyspace (`crazyspace_displacement_to_original`). Com o armature em repouso, é o mesmo que antes. Apply and Disable desliga o modificador e volta a mostrar a forma base; modificador e shape keys ficam para a próxima vez. Depois de aplicar, o Fit Shape é reescrito em repouso para que, posado com os pesos novos, fique onde estava na pose (com os pesos antigos): o shape key mora em repouso e é visto pela deformação dos pesos atuais, então sem isso o encaixe esculpido fugia a cada Apply (até 2,8 cm na Shirt 02) e só voltava com Ctrl+Z; com isso, o ajuste continua de onde parou e aplicar de novo lê a mesma forma. Smooth (padrão 0) suaviza os pesos aplicados, feito em código porque o Smooth do Blender só roda em Edit Mode ou Weight Paint. Apply and Disable devolve o Fit Shape a 0, que não muda a roupa no viewport nem no export. Configuração no objeto (`Object.fofuxo_weight_fit`), achando o modificador pelo nome. A folga padrão do Shrink to Source é 0,2% do tamanho do objeto, no máximo 2 mm, calculada a cada clique: os 2 mm fixos de antes, bons para roupa de gente, deixavam um espinho de 1 cm flutuando. O painel avisa quando só um dos dois, objeto ou fonte, aparece sem a pose (Armature desligado no viewport), porque o encaixe segue a pose e parece errar o corpo.
Por quê: o problema do usuário é a axila e a virilha, onde a roupa grossa fica mais perto do membro errado; ele quer ver e esculpir o encaixe e reaproveitar o modificador, em vez de duplicá-lo antes de aplicar.
Origem: usuário (modificador, botões dos shape keys, aplicar e desativar); Shrink to Source: sugestão da IA aceita
Não escolhido: cage do corpo inflada com distância pintada (estilo Marmoset) - no teste mudou menos de 1% dos vértices: inflar ao longo da normal não muda o ponto mais próximo nas partes arredondadas, e na axila funde braço e tronco. Operadores soltos que encolhem, transferem e apagam o shape key - o usuário quer o shape key guardado e o modificador visível. Limite: no colete, o painel lateral encosta na pele da axila, que já tem peso do braço no próprio corpo; o Shrink to Source não resolve, só esculpir.

### D-017 Circle: um vértice parado por loop e colunas pelas arestas
Decisão: o Circle (`circle.py`) faz de cada loop fechado de arestas selecionadas um círculo no plano dele, com um vértice parado por loop: o vértice ativo no loop dele; nos loops ligados por uma aresta a um loop já resolvido, o vértice na outra ponta dessa aresta (a coluna); num loop que nenhuma aresta alcança, o vértice que aponta do centro para o mesmo lado que o primeiro. Sem vértice ativo (modo aresta), o primeiro é o mais perto do X local 0, de frente (menor Y) no empate, no loop da aresta ativa se houver. Centro: o centróide de área do loop levado ao plano que passa pelo vértice parado; raio: a distância até ele, então cada loop fica com o próprio tamanho. Regular (padrão) espaça por igual a partir do vértice parado na ordem do loop; desligado, cada vértice mantém o ângulo. Numa seleção em grade (loops vizinhos em modo vértice selecionam as arestas entre eles), o loop é o caminho fechado que segue reto em cada vértice: a próxima aresta é a que não divide quad com a atual, o que também atravessa a borda de uma tampa n-gon.
Por quê: no Circle do LoopTools o centro é o círculo que melhor se ajusta, o que tira do lugar o vértice do meio do modelo, e o espaçamento começa num vértice qualquer de cada loop, então os loops de um cilindro saem girados uns em relação aos outros.
Origem: usuário (vértice ativo parado, loops encaixados, raio próprio, vértice do meio); colunas pelas arestas, centro e modo aresta: sugestão da IA
Não escolhido: círculo de melhor ajuste com o vértice só projetado (move o vértice); raio médio do loop com o centro puxado até o vértice parado (desloca o círculo para o lado do vértice num loop irregular).

### D-019 Circle em cadeia aberta fechada pelos mirrors
Decisão: o Circle aceita uma cadeia aberta de arestas selecionadas (componente que é um caminho simples) quando as duas pontas estão em planos dos modificadores Mirror ou Angle Mirror do objeto (distância até o plano no máximo o merge distance, mínimo 0,0001). Pontas em planos diferentes: o eixo do círculo é a reta onde os planos se cruzam. Mesmo plano nas duas pontas: a cadeia e o reflexo dela são ajustados como um loop fechado, com o eixo mantido no plano. O vértice parado segue a D-017; cada ponta desliza no seu plano até onde o círculo o cruza (dos dois cruzamentos, o mais perto). Regular espaça por igual entre o vértice parado e cada ponta, então um vértice parado no meio mantém também o ângulo.
Por quê: o usuário monta peças redondas com uma fatia e mirrors (dois Angle Mirror e um Mirror) e, para usar o Circle, aplicava os mirrors e depois apagava a malha gerada. Ler os planos dos modificadores evita mapear a malha avaliada de volta para a original, que o Geometry Nodes não permite.
Origem: usuário (Circle com o loop fechado pelos modificadores); eixo pelos planos, ponta deslizando no plano e espaçamento por lado: sugestão da IA

### D-018 Merge Collection: exclusão em quatro campos, objeto por objeto
Decisão: o Merge Collection tem um painel Exclude com quatro campos de collection. Sem nada excluído, o grupo usa o Collection Info de antes; com algo excluído, troca (Switch) para um caminho que percorre os objetos da collection (Collection Children recursivo, repeat zone, Object Info em Original com a Transform dele) e pula os que estão em alguma collection excluída, sub-collections incluídas. Nesse caminho o Instance Offset da collection não é descontado.
Por quê: o usuário quer juntar a collection menos algumas sub-collections. O Geometry Nodes não tira geometria já juntada, então a exclusão tem de ser antes, por objeto; manter o Collection Info no caso sem exclusão deixa os arquivos antigos exatamente como estavam e é mais rápido.
Origem: usuário (excluir collections); quatro campos fixos e o caminho por objeto: sugestão da IA
Não escolhido: collection auxiliar mantida por Python com os filhos menos os excluídos (fica desatualizada quando a collection muda fora do add-on); input do tipo lista de collections (o modificador não mostra campo para lista).

## Fatos verificados

### F-021 Collections no Geometry Nodes do Blender 5.2
Fato: o Collection Info em Original devolve os objetos na posição do mundo menos o Instance Offset da collection escolhida (o das sub-collections não conta). Existem nodes de lista: Collection Children (Recursive dá os objetos das sub-collections também), List Length, Get List Item, Filter List; o Compare aceita OBJECT. Um campo de modificador dentro de um painel aparece sem o nome do painel no começo ("Exclude 1" no painel Exclude vira "1").
Fonte: teste no Blender 5.2.3
Verificado: 2026-11-13

### F-017 Pele do braço do MetaHuman nos ossos corretivos
Fato: no corpo MetaHuman (`SKM_MHC_nrw_tal_default_BodyMesh`), a pele do braço é pesada sobretudo nos ossos corretivos e de twist (`upperarm_twistCor_*`, `upperarm_bicep_*`, `upperarm_tricep_*`, `upperarm_twist_*`), filhos do `upperarm`, e pouco no `upperarm_*`. Roupa transferida do corpo herda isso: pouco peso no `upperarm` não é erro.

### F-016 Data Transfer: operador ignora os modificadores da fonte
Fato: no 5.2.3, `bpy.ops.object.data_transfer` lê a malha original da fonte: com um Displace de 30 cm, o resultado foi igual ao sem Displace. O modificador Data Transfer lê a fonte avaliada e recebe a malha com os shape keys já aplicados (com `show_only_shape_key`, só o ativo). Aplicar um Data Transfer numa malha com shape keys é permitido. Numa cópia sem shape keys, com os vértices na forma do shape key, o resultado aplicado bateu com o do modificador vivo em todos os vértices.

### F-015 Lattice em Edit Mode pelo Python
Fato: no 5.2.3, `lattice.points` lê e escreve os dados de edição (`co_deform`, `select`, `foreach_get`), e `depsgraph_update_post` dispara durante um transform modal. O undo de operador que não é modal grava o passo antes do update, então escrita feita no handler fica fora do passo; `undo_post` e `redo_post` podem reaplicá-la. Confirmar um transform pode não gerar update nenhum, por isso o fim dele é observado por um timer. Make Regular tira a seleção de todos os pontos. `LatticePoint.co` devolve lixo em Z com o lattice em Edit Mode.

### F-013 Mesh Boolean Exact com superfície aberta
Fato: Intersect de um plano aberto com um volume fechado devolve só o pedaço do plano dentro do volume, na altura e com o material do plano; o material do volume entra nos slots do resultado sem ser usado.

### F-014 Input Object de modificador por Python
Fato: `modifier.properties.inputs.<id>.value = objeto` não faz o depsgraph ligar o modificador ao objeto (aviso "not evaluated yet"); `modifier.node_group = modifier.node_group` refaz a ligação. Escolher o objeto na interface funciona sem isso.

### F-011 Transparência sobreposta no Eevee e no Cycles
Fato: faces transparentes sobrepostas no mesmo plano e no mesmo objeto aparecem uma vez só: no Eevee Dithered (o limiar do pontilhado vem da posição, igual nas duas) e no Cycles (o raio pega uma das faces); com Z diferente, a opacidade acumula nos dois. No Eevee Blended, acumula mesmo no mesmo plano; com Transparency Overlap desligado, deixa de acumular com 0,1 mm de distância, mas não com 0,01 mm. O Dithered tem grão visível com 16 e 64 amostras e fica limpo perto de 256.
Fonte: teste no Blender 5.2.3 (render de dois quadrados a 50% e do Logo em 3D.blend)
Verificado: 2026-10-29
Afeta: D-013

### F-012 Tradução embutida do Blender ganha da do add-on
Fato: um texto que o Blender já traduz usa a tradução dele, mesmo com o add-on registrando outra ("Blur" vira "Desfocar (via filtro)"); para ter a própria tradução, usar um texto que o Blender não traduz ("Blur Size").
Fonte: teste no Blender 5.2.3 com `bpy.app.translations.pgettext_iface`
Verificado: 2026-10-29

### F-022 Ordenação Custom do Outliner (Blender 5.3)
Fato: `SpaceOutliner.sort_method` tem Alphabetical, Custom (padrão) e No Sorting. Na Custom, a ordem fica nos dados: `collection.collection_objects[i].sort_index` (alinhado com `collection.objects`, o item não aponta o objeto), `parented_sort_index` (ordem embaixo do parent) e `collection.collection_children[i].sort_index`; objetos e collections dividem a mesma numeração e se misturam. Índice -1 vai para o fim, na ordem dos dados. Python lê e escreve os três.
Fonte: teste no Blender 5.3.0 (Outliner desenhado depois de escrever os índices)
Verificado: 2026-12-04
Afeta: D-012

### F-024 Operador sem flag UNDO que troca de modo estraga o Ctrl+Z
Fato: um operador Python sem `'UNDO'` em `bl_options` não sobe `op_undo_depth`, então cada operador que ele chama (`mode_set`, `origin_set`) grava o seu próprio passo de undo: uns em Object Mode, outros em Edit Mode. O legado Quick Origin fazia isso, e o primeiro Ctrl+Z devolvia a malha em Edit Mode com a origem ainda na posição nova, e o objeto pulava; acontece sem modificador nenhum. Com `'UNDO'` no operador de fora, a mesma sequência vira um passo só e o Ctrl+Z volta tudo.
Fonte: teste com interface e eventos simulados (`--enable-event-simulate`) no Blender 5.3.1
Verificado: 2026-12-08
Afeta: quick_origin.py

### F-025 Set Origin arrasta os filhos de uma curva
Fato: `object.origin_set` numa curva (Bézier/NURBS) recalcula o parent inverse dos filhos com a matriz antiga do pai, e os filhos andam junto com a origem. Em malha e em Curves os filhos ficam no lugar. O Quick Origin compara a matriz de cada filho antes e depois e corrige o parent inverse dos que andaram.
Fonte: teste no Blender 5.3.1
Verificado: 2026-12-08
Afeta: quick_origin.py

### F-023 Outliner sobrescreve a ordem de objeto usado como alvo de modificador
Fato: na ordenação Custom do Blender 5.3.0, cada redesenho renumera também as listas embaixo das linhas de modificador. O alvo de um modificador (por exemplo o Mirror Object) aparece ali sozinho e ganha `sort_index` 0. Se o dono do modificador está em outra collection, `outliner_sort_custom` não acha o par (collection, objeto) e cai no `object_to_any_cob_map`, gravando o 0 na collection de verdade do alvo; na mesma collection, grava direto. O alvo fica preso em 0, empatado com o primeiro, e todo arrastar que o tira de lá é desfeito. No Logo em 3D.blend: o Mirror da Asa Estrutura e da Asa Cartilagem (Asas) aponta para o Corpo (Cabeça), e o Rosto é o Mirror Object de várias peças da Cabeça. Acontece sem o add-on; filtrar o conteúdo dos objetos no Outliner não resolve (o filtro vem depois da ordenação). Usar como Mirror Object um Empty, e não uma peça da pilha, resolve. Bug reportado pelo usuário ao Blender.
Fonte: código de `outliner_tree.cc` (main) e teste com interface no Blender 5.3.0
Verificado: 2026-12-04
Afeta: D-012

### F-007 Extrude Mesh em modo Edges mistura o Offset dos vizinhos
Fato: no modo Edges, o campo Offset não sai por vértice: o valor de cada vértice vem misturado com o dos vizinhos (o canto em esquadria saía pela metade). Funciona extrudar com Offset Scale 0, guardar o deslocamento num atributo de ponto e aplicar com Set Position nos vértices novos (índice ≥ número de pontos antes).
Fonte: teste no Blender 5.2.3
Verificado: 2026-10-29
Afeta: D-011

### F-008 Set Material com material vazio
Fato: Set Material sem material põe um slot vazio (None) nas faces, não mantém o material que elas tinham.
Fonte: teste no Blender 5.2.3
Verificado: 2026-10-29
Afeta: D-011

### F-001 Inputs de modificador Geometry Nodes no Blender 5.2
Fato: `modifier[identifier]` não funciona mais; usar `modifier.properties.inputs.<identifier>`, com `.value`, `.type` ('VALUE', 'ATTRIBUTE', 'LAYER') e `.attribute_name`. Input novo de um grupo reconstruído pode ficar com 0 em vez do padrão até ser definido.
Fonte: teste no Blender 5.2.2
Verificado: 2026-10-25

### F-002 Modificadores não guardam propriedades Python
Fato: `bpy.types.MirrorModifier.x = BoolProperty(...)` não registra nada (nem com get/set). Subpainel Python com `bl_parent_id = "MOD_PT_Mirror"` funciona e recebe o modificador em `self.custom_data`; ler `custom_data` no primeiro desenho de um subpainel criado depois do painel derruba o Blender.
Fonte: teste no Blender 5.2.2 e crash log (`Panel_custom_data_get`)
Verificado: 2026-10-25

### F-003 Separate Transform falha em objeto espelhado
Fato: para matriz com escala negativa, Separate Transform devolve escala 1; o tamanho de cada eixo sai certo com Transform Direction + Length.
Fonte: teste no Blender 5.2.2
Verificado: 2026-10-25
Afeta: D-008

### F-004 Peso 0 e fora do grupo são iguais no Geometry Nodes
Fato: Named Attribute de um vertex group devolve 0 para vértices fora dele; não há como diferenciar de peso 0.
Fonte: teste no Blender 5.2.2
Verificado: 2026-10-25
Afeta: D-010

### F-005 Nós que mudaram no Blender 5.2
Fato: Set Curve Normal, Resample Curve, Transform Geometry e Merge by Distance têm "Mode" como socket de menu (`'Z Up'`, `'Length'`); o trapézio do Quadrilateral tem Offset padrão de 1 m; Curve to Mesh tem input Scale, e ligado nele o raio da curva é ignorado.
Fonte: teste no Blender 5.2.2
Verificado: 2026-10-25

### F-006 Curve to Mesh com normal Z Up
Fato: o X do perfil fica no plano e o Y na direção da normal, mas o lado do plano e o sentido das faces variam com a direção de cada spline.
Fonte: teste no Blender 5.2.2
Verificado: 2026-10-25
Afeta: D-008

### F-018 Mesh Boolean Float erra o corte de malha aberta
Fato: num Difference contra uma caixa, para cortar faces abertas por um plano, o solver Float deixa vértice a mais ou faces erradas em alguns casos (Bisect em X e Y, cubo cortado); o Exact acerta todos, inclusive com vértices em cima do plano, mas é cerca de 10 vezes mais lento. O Exact divide quad não plano nos dois triângulos internos, e o corte ganha um vértice a mais em cada diagonal. Com o Float, o input Hole Tolerant some.
Fonte: teste no Blender 5.2.3 comparando com o Mirror nativo com Bisect
Verificado: 2026-11-05
Afeta: D-004

### F-019 Evaluate on Domain em Face lê Position no centro da face
Fato: um campo de Position ligado direto num Evaluate on Domain em Face é avaliado no centro de cada face. Para saber se algum vértice da face está de um lado, avaliar antes em Point (outro Evaluate on Domain) e então a média em Face.
Fonte: teste no Blender 5.2.3
Verificado: 2026-11-05
Afeta: D-004

### F-020 Mesh to Curve perde os materiais; Join cria slot vazio
Fato: a malha que sai de Mesh to Curve + Curve to Mesh não tem lista de materiais, e o objeto renderiza sem material. Join Geometry pula malha vazia (esqueleto com tudo apagado não traz a lista). Uma malha sem materiais entra no Join como um slot vazio (None), e o último link do multi-input vem primeiro na lista. No Arabesque: Join (relevo, esqueleto), apagar os vértices do esqueleto e Set Material Index 0.
Fonte: teste no Blender 5.2.3 com o Loja.blend
Verificado: 2026-11-08
Afeta: arabesque.py

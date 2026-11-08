**Português** · [English](README.md) (em desenvolvimento)

# Fofuxo Modeling Tools

Add-on para o Blender com ferramentas que agilizam a modelagem e a exportação:

- o modificador **Angle Mirror**, um Mirror com os planos girados (45° em Z
  por padrão), sem precisar de um empty;
- o modificador **Merge Collection**, que junta todos os objetos de uma
  collection numa malha só, pronta para exportar;
- o modificador **Spherical Bend**, que curva uma malha plana numa abóbada,
  com pilares e decoração opcionais;
- o modificador **Arabesque**, que transforma um esqueleto de arestas em
  caules de arabesco em relevo;
- o modificador **Offset 2D**, que cria um contorno em volta de uma forma
  plana (mesh, texto ou curva), como o offset de um programa de vetor;
- o modificador **Shadow 2D**, uma sombra projetada com cor, opacidade e
  desfoque, como a Drop Shadow do Illustrator;
- o painel **2D Layers**, que empilha as formas planas de uma collection em
  camadas, sem precisar pensar no Z;
- os botões **X/Y/Z de mirror no lattice**, que no Edit Mode copiam o que se
  move para os pontos do lado oposto;
- o modificador **Weight Fit**, que transfere os pesos de um corpo para uma
  roupa grossa sem a axila e a virilha pegarem o membro errado.

- [Instalação](#instalação)
- [Uso](#uso)
- [Licença](#licença)

## Instalação

Requer Blender 4.2 ou mais novo.

1. Baixe o `.zip` da página de [Releases](https://github.com/uayten/FofuxoModelingTools/releases).
2. No Blender, arraste o `.zip` para dentro da janela, ou vá em
   *Edit > Preferences > Get Extensions*, abra o menu ⌄ no canto superior
   direito e escolha *Install from Disk*.

Para gerar o `.zip` a partir do código:

```bash
blender --command extension build --source-dir fofuxo_modeling_tools
```

## Uso

Os modificadores novos ficam no submenu *Add Modifier > Fofuxo*.

O **Angle Mirror** espelha como o Mirror do Blender, em X, depois Y, depois Z,
mas os três planos passam pela origem do objeto girados por *Rotation*. Bisect,
Flip, Merge e Clipping funcionam como no Mirror; as UVs não são espelhadas.
O Clipping é refeito pelo add-on a cada atualização do Edit Mode: depois de um
Ctrl+Z, um vértice pode aparecer atravessado até a próxima mudança. Com Bisect ligado, as faces que cruzam o plano são cortadas por um
boolean, mais lento que o Mirror: numa esfera de 8 mil faces, cerca de 0,1 s
por atualização, contra 5 ms sem Bisect.

O **Merge Collection** é um modificador Geometry Nodes: escolha a collection no
painel e a malha do objeto passa a conter cópias de todos os objetos dela
(inclusive sub-collections, curvas e textos), já com os modificadores e
materiais deles. A collection entra como está em volta da origem do mundo,
sem rotação, e acompanha o objeto: mover ou girar o suporte move a malha
juntada. Para exportar, use uma malha vazia como suporte e esconda ou exclua a
collection de origem.

- O suporte precisa ser um objeto mesh: empties não aceitam modificadores.
- O suporte não pode estar dentro da collection que ele junta. Isso cria um
  ciclo de dependência e o resultado fica vazio.

O **Spherical Bend** também é Geometry Nodes. O **Dome Height** muda só a
altura da parte curva, como um scale Z nela: 1 deixa a abóbada redonda, abaixo
de 1 achata o topo. O topo fica onde está e a parte reta acompanha o fim do
arco; com *Use Floor* ligado, ela continua indo até o piso.

O **Arabesque** lê só as arestas da malha: desenhe o esqueleto com vértices e
arestas num plano XY do objeto. Cada vértice do esqueleto vira um anel de uma
malha low-poly em relevo, só de quads e aberta (sem tampas nem face de trás).
O perfil tem três arestas: as duas de fora, no plano, dão a espessura
(*Thickness*), e a do meio, a altura (*Height*). *Direction* escolhe o lado do
plano de onde o relevo sai. Espessura e altura são em unidades do mundo, mesmo
com o objeto escalado. Com a
interface do Blender em português, as opções aparecem traduzidas.

Os campos de grupo recebem o nome de um vertex group, digitado:

- *Stem Group* (painel *Main Stem*): os vértices do segmento principal. As
  arestas entre eles formam uma faixa contínua, que atravessa as junções sem
  cortes; as outras arestas viram extensões conectadas a ela. Sem grupo, toda
  aresta é segmento principal.
- *Thickness Group* (painel *Connected Branches*): sobrescreve a espessura
  padrão. Um vértice com peso acima de 0 fica com peso × *Max Group
  Thickness*; a espessura se ajusta pintando os pesos. Abaixo da espessura
  padrão, a altura diminui
  junto, então um peso mínimo (0,001) faz da ponta um ponto. Peso 0 conta como
  fora do grupo, porque o Geometry Nodes não diferencia os dois.

Em cada junção, as extensões são soldadas ao anel do segmento principal (ou,
sem ele, ao de uma das extensões), então a malha sai inteira. *Connect to
Stem* desliga essa solda. Para arredondar, ponha um Subdivision Surface depois
do modificador: as arestas do topo saem com Mean Crease 1, então a crista
continua viva e só as laterais arredondam.

O **Offset 2D** põe o contorno logo atrás da forma (no -Z local do objeto),
então ele aparece como borda vista de cima. Com um Subdivision Surface depois
do Offset 2D, use cantos *Sharp*: o contorno sai numa peça só e o Subdivision o
arredonda inteiro. Em *Round*, ponha o Subdivision antes. Sem material
escolhido, o contorno fica sem material.

O **Shadow 2D** usa um material com transparência *Dithered*: no Eevee, a
sombra sai lisa com cerca de 256 amostras de render; com poucas, granulada.

O **2D Layers** fica na aba *Collection* das propriedades. As collections
filhas viram pastas, e a ordem das camadas fica na árvore do painel, onde
objetos e pastas se misturam; a altura de cada camada é calculada sozinha.

No lattice, os botões **X/Y/Z** ficam no cabeçalho de ferramentas, no Edit
Mode. Eles copiam o deslocamento, não a posição: ligar não faz nenhum ponto
pular, e a assimetria que já existe continua.

O **Weight Fit** é um Data Transfer de pesos lido numa forma da roupa
encaixada no corpo. Numa roupa grossa, o ponto de pele mais próximo pode ser
o membro errado (a lateral do colete pega o braço); encaixada, cada parte
encosta na pele certa. O fluxo:

1. Selecione o corpo e depois a roupa (ativa) e escolha *Add Modifier >
   Fofuxo > Weight Fit*. O painel **Weight Fit** aparece acima dos
   modificadores.
2. Clique no botão ao lado de *Fit Shape*: ele cria o shape key do encaixe,
   que o Sculpt passa a editar. *Strength* mostra da forma original (0) à
   encaixada (1).
3. *Shrink to Source* encosta o shape key na pele, partindo dele como está;
   depois, corrija com os pincéis de sculpt e rode de novo se precisar.
4. *Apply and Disable* aplica os pesos lidos no encaixe e desliga o
   modificador. Ele e os shape keys ficam para a próxima vez, e o encaixe
   continua onde estava.

Tudo usa a pose atual do armature: o ajuste fino rende com os braços abertos,
com a axila à vista. A roupa só fica posada com os pesos que já tem, então
faça a primeira passada em repouso. O shape key do encaixe vai junto no FBX
(com valor 0); apague-o antes de exportar se não quiser.

Os modificadores Geometry Nodes ficam salvos no `.blend`, então quem abre
o arquivo sem o add-on vê o mesmo resultado.

## Licença

[GPL-3.0-or-later](LICENSE), a mesma licença do Blender.

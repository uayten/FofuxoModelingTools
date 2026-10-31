# Handoff

Atualizado: 2026-10-29

## Estado
Seis ferramentas no `main`. Angle no Mirror, Merge Collection, Arabesque e Offset 2D estão aprovados. O Offset 2D (contorno 2D com cantos em esquadria) foi aprovado com a correção para Subdivision depois dele. Spherical Bend (R-001) e 2D Layers (R-004) estão commitados e esperando teste do usuário.

No 2D Layers, o arraste com o mouse na árvore e o Ctrl+Z não foram testados de verdade. No teste automático, a árvore foi movida pela API.

## Próximo passo
R-006 Sombra 2D (Drop Shadow do Illustrator). Primeiro, perguntar o que está em "Em aberto" no item. O ponto de partida natural é um modificador Geometry Nodes no submenu Fofuxo (D-003), no molde de `offset_2d.py`: cópia da forma deslocada em XY e posta atrás em Z local, com material próprio.

## Perguntas em aberto
- Spherical Bend: no achatamento (Dome Height), o que fica fixo é o topo, como está hoje, ou a base do arco?
- Criar a release v0.1.0 no GitHub com o zip? O README manda baixar pela página de Releases, que está vazia.

## Notas para a próxima sessão
- `C:\c\` guarda só um PNG de teste perdido; o usuário ficou de apagar a pasta.
- O 2D Layers usa um node group oculto `.2D Layers <collection>` como árvore, e um timer a cada 0,25 s (D-012, F-010). Mudar a interface desse node group não dispara depsgraph.

## Ler primeiro
CLAUDE.md, este arquivo e os títulos do ROADMAP.md. Para a sombra, ler `fofuxo_modeling_tools/offset_2d.py` e D-011. Não abrir `assets/spherical_bend.blend` nem `graft/`. O `layers_2d.py` é grande: abrir só se a sombra precisar conversar com o 2D Layers.

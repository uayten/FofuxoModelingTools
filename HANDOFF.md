# Handoff

Atualizado: 2026-12-08

## Estado
Tudo commitado no `main`. Aprovados: Quick Origin (malha, curva e Curves, substitui o add-on legado; F-024 e F-025), Angle no Mirror, Merge Collection, Arabesque, Offset 2D, 2D Layers (versão antiga), Shadow 2D, Lattice Mirror, Weight Fit, e Offset 2D e Shadow 2D se ignorando (peça > sombra > contorno, D-011 e D-013).

Em teste, com os passos no ROADMAP: R-021 (Apply Modifiers with Shape Keys, substitui o add-on legado), R-019 (2D Layers com a ordem do Outliner e parent; passos 10 e 11 cobrem o Apply Location, que agora não assa a camada na malha, e o botão Fix Layers do painel, que devolve à camada as peças planas assadas antes), R-018, R-017, R-016, R-015, R-014, R-013, R-009 e R-001.

## Próximo passo
Perguntar ao usuário qual item em teste ele vai testar; os mais prováveis são o R-021 e o R-019 (Logo em 3D.blend).

## Perguntas em aberto
- Spherical Bend: no achatamento (Dome Height), o que fica fixo é o topo, como está hoje, ou a base do arco?
- Criar a release v0.1.0 no GitHub com o zip? O README manda baixar pela página de Releases, que está vazia.

## Notas para a próxima sessão
- `C:\c\` guarda só um PNG de teste perdido; o usuário ficou de apagar a pasta.
- O README (R-002) ainda não cita o Quick Origin nem o Apply Modifiers with Shape Keys, e descreve a árvore antiga do painel do 2D Layers e cantos Round no Offset 2D, que não existem mais.
- Python não tem servidor LSP configurado aqui: a navegação é por grep e leitura de trechos.

## Ler primeiro
CLAUDE.md, este arquivo e os títulos do ROADMAP.md. Não abrir `assets/spherical_bend.blend` nem `graft/`. O `layers_2d.py` é grande: abrir só se a tarefa mexer no 2D Layers.

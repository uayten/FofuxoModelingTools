# Handoff

Atualizado: 2026-11-03

## Estado
Dez ferramentas no `main`. Aprovados: Angle no Mirror, Merge Collection, Arabesque, Offset 2D, 2D Layers, Shadow 2D (por enquanto), Lattice Mirror e Weight Fit. Em teste: Clip 2D seguindo o Z do Target (R-009) e Spherical Bend (R-001).

Weight Fit (D-016, F-016): Data Transfer de pesos lido num shape key em que a roupa está encaixada no corpo, para roupa grossa na axila e na virilha. Feito para um cliente que pede roupas em lotes de 10 para personagens MetaHuman (jogo de policial, export para Unreal).

## Próximo passo
Nada em andamento. Perguntar ao usuário entre testar R-009 e R-001 ou fazer R-002 (traduzir o README.pt-BR para o README.md; ler `~/.claude/skills/project-docs/references/readme.md` antes).

## Perguntas em aberto
- Spherical Bend: no achatamento (Dome Height), o que fica fixo é o topo, como está hoje, ou a base do arco?
- Criar a release v0.1.0 no GitHub com o zip? O README manda baixar pela página de Releases, que está vazia.

## Notas para a próxima sessão
- `C:\c\` guarda só um PNG de teste perdido; o usuário ficou de apagar a pasta.
- O 2D Layers usa um node group oculto `.2D Layers <collection>` como árvore, e um timer a cada 0,25 s (D-012, F-010). Mudar a interface desse node group não dispara depsgraph.
## Ler primeiro
CLAUDE.md, este arquivo e os títulos do ROADMAP.md. Não abrir `assets/spherical_bend.blend` nem `graft/`. O `layers_2d.py` é grande: abrir só se a tarefa mexer no 2D Layers.

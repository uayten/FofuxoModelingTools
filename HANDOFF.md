# Handoff

Atualizado: 2027-01-01

## Estado
Tudo commitado no `main`. O usuário testou e aprovou em 2026-12-25 tudo o que estava em teste, inclusive o R-023 (Mirror X/Y/Z e Snap to Symmetry em curvas Bézier e lattice, `edit_mirror.py`, D-015). Em teste: R-024 (Shrink to Source deixava objeto pequeno a 2 mm da pele, `weight_fit.py`, D-016), falta o usuário testar. Release v0.1.0 publicada no GitHub em 2026-12-25, com o zip; baixado de lá, instala e roda no Blender 5.3.1; ela não tem o R-024, que está só no zip gerado na raiz do projeto.

## Próximo passo
R-002 (README.md igual ao README.pt-BR.md), o único item a fazer do ROADMAP; antes, pôr o README.pt-BR.md em dia (ver as notas).

## Perguntas em aberto
Nenhuma.

## Notas para a próxima sessão
- Espinhos do dragão (Weight Fit em objeto pequeno): `C:\UnityProjects\MyDragonShop\Produção\Dragoes\Estilosos\Chad\Chad.blend`, só leitura, testar numa cópia. O `Corpo (Chad)` está com o Armature desligado no viewport e o rig em Rest Position.
- `C:\c\` guarda só um PNG de teste perdido; o usuário ficou de apagar a pasta.
- O README (R-002) ainda não cita o Quick Origin, o Apply Modifiers with Shape Keys, o Clip 2D, o Swap Rig, o Align to World, o Circle nem o mirror e o Snap to Symmetry em curvas, e descreve a árvore antiga do painel do 2D Layers e cantos Round no Offset 2D, que não existem mais.
- Python não tem servidor LSP configurado aqui: a navegação é por grep e leitura de trechos.

## Ler primeiro
CLAUDE.md, este arquivo e os títulos do ROADMAP.md. Não abrir `assets/spherical_bend.blend` nem `graft/`. O `layers_2d.py` é grande: abrir só se a tarefa mexer no 2D Layers.

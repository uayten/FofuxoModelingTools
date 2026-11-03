# Roadmap

<!-- project-docs: só pendências; aprovado é apagado. Ordem = prioridade. Próximo ID: R-011 -->

## Em teste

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

## Em andamento

## A fazer

### R-002 [ajuste] Atualizar README.md
Ajusta: README.md
Esperado: README.md com o mesmo conteúdo do README.pt-BR.md atual.

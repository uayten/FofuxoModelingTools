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

### R-006 Sombra 2D, como a Drop Shadow do Illustrator
1. No Logo em 3D.blend, selecionar o texto DRAGON e escolher Add Modifier > Fofuxo > Shadow 2D: aparece uma sombra preta a 75%, 2 cm para a direita e 2 cm para baixo, logo atrás do contorno do Offset 2D. O modificador entra no fim da pilha, depois dos Offset 2D.
2. Mudar Offset X e Y: a sombra anda no plano do mundo. Girar o texto em Z: a sombra continua indo para o mesmo lado.
3. Mudar Color e Opacity: a sombra muda de cor e transparência; onde as peças do contorno se sobrepõem, a sombra não fica mais escura.
4. Render em Eevee com Render Samples em 256: a sombra sai lisa; com 16 amostras, sai granulada.
5. Pôr Blur Size em 3 cm: a borda da sombra esfuma para fora, sem degraus.
6. Em pt-BR, o painel mostra Desfoque, Distância Atrás, Cor e Opacidade.
7. Num objeto atrás do texto na pilha do 2D Layers, a sombra aparece por cima dele.

## Em andamento

## A fazer

### R-002 [ajuste] Atualizar README.md
Ajusta: README.md
Esperado: README.md com o mesmo conteúdo do README.pt-BR.md atual.

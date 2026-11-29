# Ferramenta de Criação de Máscaras com Triangulação

Ferramenta interativa em Python para criar **múltiplas máscaras** em imagens com **triangulação Delaunay** automática e exportação para OpenGL.

## Índice

- [Instalação](#instalação)
- [Uso](#uso)
- [Controles](#controles)
- [Workflow](#workflow)
- [Exportação OpenGL](#exportação-opengl)
- [Arquivos Salvos](#arquivos-salvos)

---

## Instalação

```bash
pip install -r requirements.txt
```

## Uso

```bash
python image_mask_tool.py <caminho_da_imagem>
```

Exemplo:
```bash
python image_mask_tool.py ../planta.jpg
```

Use `python image_mask_tool.py --autosave ../planta.jpg` para salvar alterações nas máscaras finalizadas (incluindo desfazer e limpar) em `planta.jpg.mascaras.npz`, ao lado da imagem. Use o mesmo comando para continuar a edição com as máscaras salvas.

---

## Controles

### Modos de Operação
| Tecla | Função |
|-------|--------|
| **[e]** | Entrar no Modo EDIÇÃO (criar máscaras) |
| **[q]** | Voltar para Modo VISUALIZAÇÃO |
| **[t]** | Entrar no Modo TRIANGULAÇÃO |
| **[m]** | Entrar no Modo FRAMES |

### Modo EDIÇÃO
| Tecla | Função |
|-------|--------|
| **[p]** | Adicionar ponto na posição do cursor |
| **[z] / [Backspace]** | Remover último ponto |
| **[f] / [ENTER]** | Finalizar polígono (mínimo 3 pontos) |
| **[h] / [v]** | Mostrar/ocultar os vértices das máscaras finalizadas |

O ponteiro mantém o tamanho na tela ao ampliar a imagem. Com os vértices visíveis, **[p]** reutiliza o vértice próximo destacado em amarelo.

### Modo TRIANGULAÇÃO
| Tecla | Função |
|-------|--------|
| **[b]** | Voltar para modo de máscaras |
| **[w]** | Toggle wireframe ↔ filled |
| **[+/-]** | Ajustar opacidade |
| **[h]** | Mostrar/ocultar vértices |
| **[s]** | Exportar para OpenGL |

### Controles Gerais
| Tecla | Função |
|-------|--------|
| **[u]** | Desfazer (remove última máscara) |
| **[c]** | Limpar (remove todas as máscaras) |
| **[r]** | Resetar (limpa pontos atuais) |
| **[i]** | Salvar a imagem Low Poly final em PNG (fora do modo Frames) |
| **[ESC]** | Sair |

---

## Workflow

### 1. Criar Máscaras

1. Pressione **[e]** para entrar no modo EDIÇÃO
2. Posicione o mouse e pressione **[p]** para adicionar pontos
3. Mínimo de 3 pontos necessários
4. Pressione **[f]** ou **[ENTER]** para finalizar o polígono
5. A máscara é criada com uma cor automática
6. Repita para criar mais máscaras

**Dica**: Use **[z]** ou **[Backspace]** para corrigir pontos errados

### 2. Visualizar Triangulação

1. Pressione **[t]** para entrar no modo TRIANGULAÇÃO
2. O programa triangula todas as máscaras automaticamente
3. Use controles interativos:
   - **[w]** para alternar wireframe/preenchido
   - **[+/-]** para ajustar transparência
   - **[h]** para mostrar/ocultar vértices

### 3. Acompanhar a construção por frames

Pressione **[m]** após criar as máscaras. O quadro 0 mostra a imagem original; a cada passo, a próxima máscara é renderizada em Low Poly sobre o resultado anterior. Use **[j]** e **[l]** para navegar quadro a quadro ou **Espaço** para reproduzir e pausar. A reprodução avança um quadro por segundo. Pressione **[b]** para voltar ao modo anterior.

Pressione **[i]** para exportar sem textos ou guias. Pressione **Enter** no terminal para salvar o quadro atual em PNG com o nome padrão, por exemplo, `<nome>_frame_001.png`, ou digite um caminho com extensão `.mp4` para salvar a sequência completa em vídeo. O vídeo começa na imagem original e exibe cada etapa por um segundo.

### 4. Salvar a imagem Low Poly final

Fora do modo Frames, pressione **[i]** após criar as máscaras. Digite o caminho do PNG no terminal ou pressione **Enter** para salvar como `<nome>_polyart.png` ao lado da imagem original. O PNG usa triângulos preenchidos sem guias de edição e preserva as áreas sem triângulos.

### 5. Exportar para OpenGL

1. No modo TRIANGULAÇÃO, pressione **[s]**
2. Digite o caminho de destino (ex: `./output`)
3. Três arquivos são gerados (veja seção abaixo)

---

## Exportação OpenGL

### Como Exportar

1. Crie máscaras no modo EDIÇÃO
2. Pressione **[t]** para TRIANGULAÇÃO
3. Pressione **[s]** para exportar
4. Indique o diretório de saída

### Arquivos Gerados

#### 1. **vertices.txt** - Coordenadas dos Vértices

```
# Total de vértices: 45
# Formato: x y z w (NDC - Normalized Device Coordinates)
-0.771429 -0.675000 0.0 1.0
-0.321429 -0.787500 0.0 1.0
-0.900000 -0.900000 0.0 1.0
...
```

- Coordenadas em NDC: `[-1, 1]`
- Componentes: `x y z w` (z=0 para 2D, w=1)
- **Vértices duplicados**: 3 vértices por triângulo
- Total: `num_triangles × 3` vértices
- Eixo Y invertido (compatível com OpenGL)
- Escala automática: centralizado em 90% da tela

#### 2. **triangles.txt** - Índices de Topologia

```
# Total de triângulos: 15
# Formato: v1 v2 v3 (índices base-0)
0 1 2
3 4 5
6 7 8
...
```

- Índices sequenciais (triângulo N usa vértices 3N, 3N+1, 3N+2)
- Base-0: primeiro vértice é índice 0
- Define conectividade entre vértices

#### 3. **colors.txt** - Cores por Vértice (Principal)

```
# Total de cores: 45
# Formato: r g b a (0.0-1.0)
0.45 0.78 0.32 1.0
0.45 0.78 0.32 1.0
0.45 0.78 0.32 1.0
0.23 0.89 0.12 1.0
...
```

- 3 cores idênticas por triângulo (efeito flat shading)
- Cor = média dos pixels na região do triângulo original
- Componentes: `r g b a` (0.0 a 1.0)
- **Quantidades**: 3 cores por triângulo

#### 4. **triangle_colors.txt** - Cores por Triângulo (Backup)

```
# Total de triângulos: 15
# Formato: r g b a (0.0-1.0)
0.45 0.78 0.32 1.0
0.23 0.89 0.12 1.0
...
```

- Uma cor por triângulo (versão resumida)
- Utilitário para debug ou renderização alternativa

### Consistência de Dados

Para N triângulos:
- `vertices.txt`: 3N linhas (vértices duplicados)
- `triangles.txt`: N linhas
- `colors.txt`: 3N linhas (3 cores idênticas por triângulo)
- `triangle_colors.txt`: N linhas

### Estratégia de Vértices Duplicados

Para evitar conflitos de cores em vértices compartilhados:
- Cada triângulo obtém seus próprios 3 vértices
- Três vértices recebem a mesma cor (cor do triângulo)
- Shader usa `flat` qualifier para evitar interpolação
- Resultado: cor uniforme por triângulo (efeito Low Poly Art)

### Uso em OpenGL

```glsl
// Vertex Shader
#version 120
varying flat vec4 color;

void main() {
    gl_Position = vec4(position, 0.0, 1.0);
    color = vertexColor;
}

// Fragment Shader
#version 120
varying flat vec4 color;

void main() {
    gl_FragColor = color;
}
```

Carregue os arquivos:
1. `vertices.txt` → VBO para posições (NDC)
2. `colors.txt` → VBO para cores
3. `triangles.txt` → IBO para índices
4. Renderize com `glDrawElements(GL_TRIANGLES, ...)`

---

## Arquivos Salvos

Quando você exporta, os arquivos são salvos no diretório especificado:

```
output/
├── vertices.txt          (coordenadas dos vértices)
├── triangles.txt         (índices de conectividade)
├── colors.txt            (cores por vértice)
└── triangle_colors.txt   (cores por triângulo - backup)
```

---

## Requisitos

- Python 3.7+
- opencv-python
- numpy
- scipy

Veja `requirements.txt` para versões específicas.

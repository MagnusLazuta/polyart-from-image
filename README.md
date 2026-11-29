# 🎨 polyart-from-image

Software que transforma imagens em **Low Poly Art** (arte poligonal) usando **máscaras** desenhadas pelo usuário.

O fluxo é simples: você abre uma imagem, delimita regiões com máscaras clicando pontos, o sistema triangula essas regiões com **Delaunay**, colore cada triângulo com a média dos pixels da imagem original e exporta a geometria em arquivos `.txt` prontos para serem renderizados em **OpenGL**.

| Etapas na ferramenta Python | Resultado em OpenGL |
|---|---|
| ![Máscaras](programa_python_com_as_mascaras.png) | ![OpenGL](programa_opengl_rondando_com_imagem.png) |

---

## 📑 Índice

- [Como funciona](#-como-funciona)
- [Estrutura do projeto](#-estrutura-do-projeto)
- [Requisitos](#-requisitos)
- [Instalação](#-instalação)
- [Uso](#-uso)
- [Controles](#controles)
- [Arquivos de saída](#-arquivos-de-saída)
- [Compartilhando no WhatsApp](#-compartilhando-no-whatsapp)
- [Usando a saída em OpenGL](#-usando-a-saída-em-opengl)
- [Documentação](#-documentação)

---

## 🧠 Como funciona

```
Imagem (PNG/JPG)
   ↓
[image_mask_tool.py]  Interface interativa
   ├─ Usuário cria múltiplas máscaras por clique de pontos
   ├─ Pontos de máscaras vizinhas são fundidos (KD-Tree, < 5 px)
   ├─ Cada máscara é triangulada com Delaunay e filtrada por centróide
   ├─ --autosave grava/reabre as máscaras ao lado da imagem (.npz)
   ├─ Modo Frames: cada etapa vira um quadro → PNG do quadro ou MP4 da sequência
   └─ [i] salva a imagem Low Poly final em PNG
   ↓
[export_geometry.py]  Exportação para OpenGL
   ├─ Duplica os vértices (3 por triângulo) → cor uniforme por triângulo
   ├─ Calcula a cor média dos pixels da imagem dentro de cada triângulo
   ├─ Centraliza, escala (90% da tela) e converte para NDC [-1, 1]
   └─ Grava 3 arquivos de texto
   ↓
vertices.txt + triangles.txt + colors.txt
   ↓
[C++ / OpenGL]  Carrega em VBOs/IBO e renderiza com glDrawElements()
```

Pontos-chave do pipeline:

- **Máscaras complementares** — uma nova máscara nunca sobrepõe as já criadas; as regiões são disjuntas.
- **Triangulação Delaunay** — só são mantidos os triângulos cujo centróide está dentro da máscara.
- **Vértices duplicados** — cada triângulo possui seus próprios 3 vértices, permitindo atribuir a ele uma cor própria.
- **Cores Low Poly** — a cor de cada triângulo é a média dos pixels da imagem original na área do triângulo (BGR → RGB normalizado).
- **Normalização automática** — a geometria é centralizada e escalada para ocupar ~90% da tela, independentemente da resolução da imagem.

---

## 📁 Estrutura do projeto

```
polyart-from-image/
├── README.md                        # Este arquivo
├── planta.jpg                       # Imagem de exemplo
│
├── programa_python_com_as_mascaras.png
├── programa_python_com_triangulacao.png
├── programa_python_com_triangulacao_arestas.png
├── programa_python_com_triangulacao_arestas_vertices.png
├── programa_opengl_rondando_com_imagem.png
│
└── extraction_vertex_image/
    ├── image_mask_tool.py           # Interface interativa (máscaras, frames, triangulação)
    ├── export_geometry.py           # Exportador para formato OpenGL
    ├── requirements.txt             # Dependências Python
    ├── output/                      # Exemplo de saída gerada
    │   ├── vertices.txt
    │   ├── triangles.txt
    │   └── colors.txt
    └── documentation/
        ├── DOCUMENTATION_INDEX.md   # Mapa da documentação
        ├── README_MASK_TOOL.md      # Manual completo de uso da ferramenta
        ├── PIPELINE_EXPLANATION.md  # Explicação técnica detalhada
        ├── DATA_FLOW.md             # Diagramas de fluxo de dados
        └── SESSION_PROMPTS.md
```

---

## 💻 Requisitos

- **Python 3.7+**
- Sistema com interface gráfica (a ferramenta usa janelas do OpenCV)
- Para a renderização final: compilador C++ e OpenGL (GLFW/GLEW ou equivalente)

Dependências Python:

| Pacote | Versão |
|---|---|
| `opencv-python` | >= 4.5.0 |
| `numpy` | >= 1.19.0 |
| `scipy` | >= 1.7.0 |
| `shapely` | >= 1.8.0 |

Opcional:

- **FFmpeg** — para converter vídeos já gerados para WhatsApp/Stories (ver [Compartilhando no WhatsApp](#-compartilhando-no-whatsapp))

---

## ⚙️ Instalação

```bash
cd extraction_vertex_image
pip install -r requirements.txt
```

---

## ▶️ Uso

```bash
python image_mask_tool.py <caminho_da_imagem>
```

Exemplo:

```bash
python image_mask_tool.py ../planta.jpg
```

Para salvar as máscaras automaticamente e retomar a edição depois, use:

```bash
python image_mask_tool.py --autosave ../planta.jpg
```

Ao criar, desfazer ou limpar máscaras, a ferramenta atualiza `planta.jpg.mascaras.npz` ao lado da imagem. Abra a mesma imagem com `--autosave` para recuperar as máscaras e seus vértices.

### Fluxo de trabalho

**1. Criar máscaras**
1. Pressione **`e`** para entrar no modo **EDIÇÃO**.
2. Posicione o mouse e pressione **`p`** para adicionar pontos (mínimo de 3).
3. Pressione **`f`** ou **`ENTER`** para finalizar o polígono — a máscara é criada com uma cor automática.
4. Repita para criar quantas máscaras quiser.

**2. Triangular**
1. Pressione **`t`** para entrar no modo **TRIANGULAÇÃO**.
2. As máscaras são trianguladas automaticamente (Delaunay + filtragem).

**3. Acompanhar a construção por frames**
- Pressione **`m`** após criar as máscaras. O frame 0 mostra a foto original; cada frame seguinte incorpora mais uma máscara em Low Poly, na ordem de criação.
- Use **`j`** e **`l`** para voltar e avançar, **Espaço** para reproduzir ou pausar (um frame por segundo) e **`b`** para voltar ao modo anterior.
- Pressione **`i`** no modo Frames para exportar sem textos ou guias. Pressione **Enter** para salvar o quadro atual em PNG ao lado da imagem original (ex.: `planta_frame_001.png`) ou digite um caminho com extensão `.mp4` para salvar a sequência completa em vídeo, com um segundo por quadro.

**4. Exportar a imagem final ou a geometria**
- **Imagem Low Poly:** fora do modo Frames, pressione **`i`** e informe o caminho do PNG. Pressione **Enter** para salvar como `planta_polyart.png` ao lado da imagem original. O PNG mantém a resolução original e os pixels nas áreas sem triângulos.
- **Geometria OpenGL:** no modo de triangulação, pressione **`s`** e informe o diretório de destino (ex.: `./output`).

| ![Triangulação](programa_python_com_triangulacao.png) |
|:---:|
| *Modo triangulação* |

| ![Arestas](programa_python_com_triangulacao_arestas.png) | ![Vértices](programa_python_com_triangulacao_arestas_vertices.png) |
|:---:|:---:|
| *Visualização de arestas* | *Visualização de vértices* |

---

## Controles

### Modos de operação

| Tecla | Função |
|-------|--------|
| **`e`** | Entrar no modo EDIÇÃO (criar máscaras) |
| **`q`** | Voltar para o modo VISUALIZAÇÃO |
| **`t`** | Entrar no modo TRIANGULAÇÃO |
| **`b`** | Voltar do modo triangulação para visualização |
| **`m`** | Entrar no modo Frames |

### Modo EDIÇÃO

| Tecla | Função |
|-------|--------|
| **`p`** | Adicionar ponto na posição do cursor |
| **`z` / `Backspace`** | Remover último ponto |
| **`f` / `ENTER`** | Finalizar o polígono (mínimo 3 pontos) |
| **`h`** / **`v`** | Mostrar/ocultar os vértices das máscaras finalizadas |

O ponteiro mantém o tamanho na tela ao ampliar a imagem. Quando os vértices estão visíveis, o vértice próximo que será reutilizado por **`p`** fica marcado em amarelo.

### Modo TRIANGULAÇÃO

| Tecla | Função |
|-------|--------|
| **`w`** | Alternar wireframe ↔ preenchido |
| **`+` / `-`** | Ajustar a opacidade |
| **`h`** | Mostrar/ocultar vértices |
| **`s`** | Exportar para OpenGL |

### Modo Frames

| Tecla | Função |
|-------|--------|
| **`j`** / **`l`** | Quadro anterior / próximo |
| **Espaço** | Reproduzir / pausar |
| **`i`** | Salvar o quadro atual em PNG ou a sequência completa em MP4 |
| **`b`** | Voltar ao modo anterior |

### Controles gerais

| Tecla | Função |
|-------|--------|
| **`u`** | Desfazer (remove a última máscara) |
| **`c`** | Limpar (remove todas as máscaras) |
| **`r`** | Resetar (limpa os pontos atuais) |
| **`s`** | Salvar as máscaras em PNG (fora do modo triangulação) |
| **`i`** | Salvar a imagem Low Poly final em PNG (fora do modo Frames) |
| **`ESC`** | Sair |

---

## 📂 Arquivos de saída

Ao exportar, são gravados no diretório indicado:

```
output/
├── vertices.txt     # Coordenadas dos vértices (NDC)
├── triangles.txt    # Índices de conectividade
└── colors.txt       # Cores RGBA por vértice
```

### `vertices.txt` — coordenadas

```
# Total de vértices: 45
# Formato: x y z w (coordenadas homogêneas NDC)
-0.771429 -0.675000 0.0 1.0
-0.321429 -0.787500 0.0 1.0
```

- Valores em **NDC**: `[-1, 1]`
- `z = 0.0` (2D) e `w = 1.0` (homogêneas)
- **3 vértices por triângulo** (duplicados) → total = `N × 3`

### `triangles.txt` — topologia

```
# Total de triângulos: 15
# Formato: v1 v2 v3 (índices base-0)
0 1 2
3 4 5
```

- O triângulo `N` usa os vértices `3N`, `3N+1`, `3N+2`

### `colors.txt` — cores

```
# Total de cores: 45
# Formato: r g b a (RGBA normalizados [0-1])
0.344708 0.397273 0.094741 1.000000
```

- **3 cores idênticas por triângulo** (mesma cor para os 3 vértices duplicados)
- `alpha` sempre `1.0`
- Cor = média dos pixels da imagem original dentro do triângulo

### Consistência dos dados

Para `N` triângulos:

| Arquivo | Linhas |
|---|---|
| `vertices.txt` | `3N` |
| `triangles.txt` | `N` |
| `colors.txt` | `3N` |

---

## 📤 Compartilhando no WhatsApp

O MP4 gerado pelo modo Frames (`i` com caminho `.mp4`) já pode ser enviado direto. Para encolher ou acelerar um vídeo existente, use FFmpeg (instale com `sudo apt install ffmpeg` ou `brew install ffmpeg`):

```bash
# Versão leve para enviar como vídeo no WhatsApp (H.264 baseline)
ffmpeg -i lotus.mp4 -map 0:v:0 -c:v libx264 -profile:v baseline -level:v 3.1 \
  -pix_fmt yuv420p -crf 22 -movflags +faststart -an lotus_whatsapp.mp4

# Versão acelerada para caber num Story/Status de 15 s
ffmpeg -i lotus.mp4 -vf 'setpts=PTS*15/32,fps=24' -t 15 \
  -c:v libx264 -profile:v baseline -level:v 3.1 -pix_fmt yuv420p \
  -crf 22 -movflags +faststart -an lotus_story_15s.mp4

# Prévia em GIF animado (6 s, em loop)
ffmpeg -i lotus.mp4 -filter_complex \
  'setpts=PTS*3/16,fps=10,scale=480:-2:flags=lanczos,split[a][b];[b]palettegen[p];[a][p]paletteuse' \
  -an -loop 0 lotus_whatsapp.gif
```

| Arquivo | Formato | Duração |
|---|---|---|
| `lotus_whatsapp.mp4` | MP4 H.264 | 32 s (original, mais leve) |
| `lotus_story_15s.mp4` | MP4 H.264 | 15 s (acelerado p/ Story) |
| `lotus_whatsapp.gif` | GIF | 6 s (prévia em loop) |

Ajuste `setpts` e `-t` para outras velocidades: `PTS*15/32` comprime 32 s em 15 s; para dobrar a velocidade use `PTS*1/2` e `-t 16`.

---

## 🚀 Usando a saída em OpenGL

O formato foi pensado para carregamento direto em buffers de GPU:

1. `vertices.txt` → **VBO** de posições (`layout location = 0`, `vec4`)
2. `colors.txt` → **VBO** de cores (`layout location = 1`, `vec4`)
3. `triangles.txt` → **IBO** (`GL_ELEMENT_ARRAY_BUFFER`)
4. Renderizar com `glDrawElements(GL_TRIANGLES, ...)`

Como os vértices são duplicados e cada triângulo recebe uma cor única, use o qualificador **`flat`** nos shaders para evitar interpolação de cor:

```glsl
// Vertex Shader
#version 330 core
layout (location = 0) in vec4 position;
layout (location = 1) in vec4 color;
flat out vec4 vertex_color;

void main() {
    gl_Position = position;      // já em NDC — sem matriz de projeção
    vertex_color = color;
}
```

```glsl
// Fragment Shader
#version 330 core
flat in vec4 vertex_color;
out vec4 frag_color;

void main() {
    frag_color = vertex_color;  // cor uniforme por triângulo
}
```

Detalhes completos (criação de VBOs/VAO, carregamento dos arquivos, pipeline de renderização) estão em [`PIPELINE_EXPLANATION.md`](extraction_vertex_image/documentation/PIPELINE_EXPLANATION.md).

---

## 📚 Documentação

Toda a documentação está em [`extraction_vertex_image/documentation/`](extraction_vertex_image/documentation/DOCUMENTATION_INDEX.md):

| Documento | Conteúdo | Quando ler |
|---|---|---|
| [`README_MASK_TOOL.md`](extraction_vertex_image/documentation/README_MASK_TOOL.md) | Manual completo da ferramenta | Para **usar** o software |
| [`PIPELINE_EXPLANATION.md`](extraction_vertex_image/documentation/PIPELINE_EXPLANATION.md) | Explicação técnica de cada função, classe e transformação | Para **entender/modificar** o código |
| [`DATA_FLOW.md`](extraction_vertex_image/documentation/DATA_FLOW.md) | Diagramas ASCII do fluxo de dados (Python → GPU) | Para **aprender visualmente** |
| [`DOCUMENTATION_INDEX.md`](extraction_vertex_image/documentation/DOCUMENTATION_INDEX.md) | Mapa da documentação e cheat sheets | Para **navegar** |

---

## 📄 Licença

Projeto de estudo — sinta-se livre para adaptar e estender.

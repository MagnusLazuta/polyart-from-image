# Data Flow Diagrams - extraction_vertex_image

## 1️⃣ Fase 1: Captura e Máscaras

```
┌─────────────────────────────────────────┐
│         IMAGEM ORIGINAL (PNG/JPG)       │
│  ┌─────────────────────────────────┐   │
│  │         Pixels RGB              │   │
│  │  (altura × largura × 3 canais)  │   │
│  └─────────────────────────────────┘   │
└─────────────────────────────────────────┘
           ↓ cv2.imread()
┌─────────────────────────────────────────┐
│     image_mask_tool.py INITIALIZATION   │
│                                         │
│  self.image = array[H×W×3]              │
│  self.masks = []                        │
│  self.mask_colors = []                  │
│  self.current_points = []               │
└─────────────────────────────────────────┘
```

## 2️⃣ Fase 2: Interface e Clique de Pontos

```
┌──────────────────────────────────────────────────┐
│              MODO EDIÇÃO [e]                    │
├──────────────────────────────────────────────────┤
│                                                  │
│  Usuário move mouse → mouse_callback()          │
│       self.mouse_pos = (x, y)                   │
│                                                  │
│  Usuário clica [p] → add_point()                │
│       self.current_points.append((x, y))        │
│                                                  │
│  current_points = [                             │
│      (100, 100),                                │
│      (200, 150),                                │
│      (180, 250),                                │
│      (100, 200)                                 │
│  ]  # 4 pontos                                  │
│                                                  │
└──────────────────────────────────────────────────┘
```

## 3️⃣ Fase 3: Criação de Máscara

```
            Usuário clica [f] ENTER
                    ↓
    finalize_current_mask()
            ↓
    ┌─────────────────────────────────┐
    │ Converte pontos em polígono     │
    │ current_points → numpy array    │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ Cria máscara binária vazia      │
    │ mask = zeros([H, W])            │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ cv2.fillPoly(mask, [points], 255)│
    │ Preenche polígono com branco    │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ Aplica MÁSCARA COMPLEMENTAR     │
    │ Remove áreas já cobertas         │
    │ new_mask = mask AND NOT(old)     │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ Armazena:                       │
    │ self.masks.append(new_mask)     │
    │ self.mask_colors.append(color)  │
    │ self.mask_original_points.append(│
    │     current_points)             │
    └─────────────────────────────────┘
```

**Visualização:**
```
Antes (combinada):    Depois (apenas nova):
┌─────────┐           ┌─────────┐
│ █████   │           │     ███ │
│ █████   │           │     ███ │
│         │    →      │     ███ │
│         │           │         │
└─────────┘           └─────────┘
 Máscara 1             Máscara 2
                    (sem sobreposição)
```

## 4️⃣ Fase 4: Triangulação

```
              Usuário clica [t]
                    ↓
    TriangulationManager()
            ↓
    ┌─────────────────────────────────────┐
    │ extract_all_contours()              │
    ├─────────────────────────────────────┤
    │                                     │
    │ Para cada máscara:                  │
    │   Usa mask_original_points          │
    │   Converte para numpy array         │
    │   Resultado: contour_points         │
    │                                     │
    │ contour_points = [                  │
    │   [100, 100],  # ponto 0            │
    │   [200, 150],  # ponto 1            │
    │   [180, 250],  # ponto 2            │
    │   [100, 200]   # ponto 3            │
    │ ]                                   │
    │                                     │
    └─────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────────┐
    │ detect_shared_points()              │
    ├─────────────────────────────────────┤
    │                                     │
    │ 1. Coleta todos os pontos           │
    │    all_points = [p1, p2, ..., p_n] │
    │                                     │
    │ 2. Constrói KDTree (busca rápida)   │
    │    tree = cKDTree(all_points)       │
    │                                     │
    │ 3. Encontra pares próximos (<5px)   │
    │    pairs = tree.query_pairs(r=5)    │
    │                                     │
    │ 4. Funde com Union-Find             │
    │    groups = merge_nearby_points()   │
    │                                     │
    │ Resultado: global_points            │
    │ (pontos compartilhados fundidos)    │
    │                                     │
    └─────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────────┐
    │ triangulate_all()                   │
    ├─────────────────────────────────────┤
    │                                     │
    │ Para cada máscara:                  │
    │   1. Aplica Delaunay                │
    │      delaunay = Delaunay(pontos)    │
    │                                     │
    │   2. Filtra triângulos              │
    │      Para cada triângulo:           │
    │        - Calcula centróide          │
    │        - Se centróide DENTRO        │
    │          da máscara: MANTÉM         │
    │        - Senão: DESCARTA            │
    │                                     │
    │   3. Armazena triângulos válidos    │
    │      tri_mask.triangles = [         │
    │          [0, 1, 2],   # tri 1       │
    │          [1, 2, 3],   # tri 2       │
    │      ]                              │
    │                                     │
    └─────────────────────────────────────┘
            ↓
    TriangulatedMask[] criadas ✓
```

**Visualização da Filtragem Delaunay:**
```
┌──────────────────────────────┐
│    Pontos (4 no contorno)    │
│                              │
│  (0) ────────────────── (1)  │
│   │                    │     │
│   │      ╱  ╲          │     │
│   │     ╱  ✓ ╲    ✗    │     │
│   │    ╱      ╲        │     │
│  (3) ────────────────── (2)  │
│                              │
│  Delaunay gera: 4 triângulos │
│  Filtragem mantém: 2 triângulos│
│  (cujos centróides estão      │
│   dentro da máscara)          │
│                              │
└──────────────────────────────┘
```

## 5️⃣ Fase 5: Exportação

```
              Usuário clica [s]
                    ↓
    export_geometry.py
    export_triangulation_data()
            ↓
    ┌─────────────────────────────────────────────────┐
    │ LOOP: Para cada triângulo na triangulação      │
    ├─────────────────────────────────────────────────┤
    │                                                 │
    │ for tri_mask in triangulated_masks:            │
    │   for triangle in tri_mask.triangles:          │
    │                                                 │
    │   ┌──────────────────────────────────────────┐│
    │   │ Extrair pontos do triângulo              ││
    │   │ pts = [v1, v2, v3]  # (x, y)            ││
    │   └──────────────────────────────────────────┘│
    │                    ↓                           │
    │   ┌──────────────────────────────────────────┐│
    │   │ DUPLICAR VÉRTICES (estratégia chave!)   ││
    │   │                                          ││
    │   │ export_vertices.append(v1)              ││
    │   │ export_vertices.append(v2)              ││
    │   │ export_vertices.append(v3)              ││
    │   │                                          ││
    │   │ Resultado: cada triângulo tem 3 vértices││
    │   │ (podem estar nas mesmas posições!)      ││
    │   └──────────────────────────────────────────┘│
    │                    ↓                           │
    │   ┌──────────────────────────────────────────┐│
    │   │ CALCULAR COR MÉDIA (Low Poly Art)       ││
    │   │                                          ││
    │   │ 1. Cria máscara do triângulo             ││
    │   │    tri_mask_img = zeros()                ││
    │   │    cv2.fillPoly(tri_mask_img, [pts], 255)││
    │   │                                          ││
    │   │ 2. Extrai pixels dentro                  ││
    │   │    masked_pixels = image[tri_mask > 0]  ││
    │   │                                          ││
    │   │ 3. Calcula média                         ││
    │   │    avg_color = masked_pixels.mean()     ││
    │   │    r, g, b = avg_color / 255.0          ││
    │   │                                          ││
    │   │ 4. Atribui aos 3 vértices                ││
    │   │    export_colors.append([r, g, b, 1.0]) ││
    │   │    export_colors.append([r, g, b, 1.0]) ││
    │   │    export_colors.append([r, g, b, 1.0]) ││
    │   │                                          ││
    │   │ Resultado: cada triângulo tem cor unifor││
    │   └──────────────────────────────────────────┘│
    │                                                 │
    │   ┌──────────────────────────────────────────┐│
    │   │ ÍNDICES SEQUENCIAIS                      ││
    │   │                                          ││
    │   │ tri_idx = 0                              ││
    │   │ export_triangles.append([0, 1, 2])      ││
    │   │ tri_idx = 1                              ││
    │   │ export_triangles.append([3, 4, 5])      ││
    │   │ tri_idx = 2                              ││
    │   │ export_triangles.append([6, 7, 8])      ││
    │   │ ...                                       ││
    │   │                                          ││
    │   └──────────────────────────────────────────┘│
    │                                                 │
    └─────────────────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────────────────────┐
    │ CÁLCULO DE BOUNDING BOX E ESCALA               │
    ├─────────────────────────────────────────────────┤
    │                                                 │
    │ xs = [v[0] for v in export_vertices]           │
    │ ys = [v[1] for v in export_vertices]           │
    │                                                 │
    │ min_x, max_x = min(xs), max(xs)                │
    │ min_y, max_y = min(ys), max(ys)                │
    │                                                 │
    │ center_x = (min_x + max_x) / 2                 │
    │ center_y = (min_y + max_y) / 2                 │
    │                                                 │
    │ range_x = max_x - min_x                        │
    │ range_y = max_y - min_y                        │
    │                                                 │
    │ scale_x = 0.9 / range_x                        │
    │ scale_y = 0.9 / range_y                        │
    │                                                 │
    └─────────────────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────────────────────┐
    │ CONVERSÃO PARA NDC                             │
    ├─────────────────────────────────────────────────┤
    │                                                 │
    │ Para cada vértice (x, y):                       │
    │                                                 │
    │ 1. Centraliza                                   │
    │    centered_x = (x - center_x) * scale_x      │
    │    centered_y = (y - center_y) * scale_y      │
    │                                                 │
    │ 2. Converte para NDC [-1, 1]                   │
    │    ndc_x = centered_x * 2.0                    │
    │    ndc_y = centered_y * 2.0                    │
    │                                                 │
    │ 3. Adiciona z e w                              │
    │    ndc_z = 0.0   (2D)                          │
    │    ndc_w = 1.0   (homogêneas)                  │
    │                                                 │
    │ Resultado: (ndc_x, ndc_y, 0.0, 1.0)           │
    │                                                 │
    └─────────────────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────────────────────┐
    │ ESCRITA DE ARQUIVOS                             │
    │                                                 │
    │ output/vertices.txt       (45 vértices)         │
    │ output/triangles.txt      (15 triângulos)       │
    │ output/colors.txt         (45 cores)            │
    │ output/triangle_colors.txt (15 cores - backup)  │
    │                                                 │
    └─────────────────────────────────────────────────┘
```

## 6️⃣ Fase 6: Carregamento C++

```
         load_triangles.cpp
    LoadTriangles(path, num_ind, type)
            ↓
    ┌─────────────────────────────────┐
    │ Lê vertices.txt                 │
    │                                 │
    │ ndc_coefficients = [             │
    │   -0.771, -0.675, 0.0, 1.0,     │
    │   -0.321, -0.787, 0.0, 1.0,     │
    │   -0.900, -0.900, 0.0, 1.0,     │
    │   ...  (45 floats total)         │
    │ ]                               │
    │                                 │
    │ Tamanho: 45 vértices × 4 = 180 │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ Lê colors.txt                   │
    │                                 │
    │ color_coefficients = [           │
    │   0.344, 0.397, 0.094, 1.0,     │
    │   0.344, 0.397, 0.094, 1.0,     │
    │   0.344, 0.397, 0.094, 1.0,     │
    │   ... (45 floats total)          │
    │ ]                               │
    │                                 │
    │ Nota: 3 cores iguais por tri    │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ Lê triangles.txt                │
    │                                 │
    │ indices = [                     │
    │   0, 1, 2,       # triângulo 0  │
    │   3, 4, 5,       # triângulo 1  │
    │   6, 7, 8,       # triângulo 2  │
    │   ...  (45 uints total)         │
    │ ]                               │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ GPU: Cria VBO de Vértices       │
    │                                 │
    │ glGenBuffers(1, &VBO_NDC)       │
    │ glBindBuffer(ARRAY_BUFFER, VBO) │
    │ glBufferData(GL_STATIC_DRAW)    │
    │                                 │
    │ GPU MEMORY:                     │
    │ ┌─────────────────────────────┐ │
    │ │ VBO_NDC                     │ │
    │ │ [x1,y1,z1,w1] [...] [x45...] │ │
    │ │  180 floats on GPU          │ │
    │ └─────────────────────────────┘ │
    │                                 │
    │ Atributo location 0 (vec4)      │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ GPU: Cria VBO de Cores          │
    │                                 │
    │ glGenBuffers(1, &VBO_Color)     │
    │ glBindBuffer(ARRAY_BUFFER, VBO) │
    │ glBufferData(GL_STATIC_DRAW)    │
    │                                 │
    │ GPU MEMORY:                     │
    │ ┌─────────────────────────────┐ │
    │ │ VBO_Color                   │ │
    │ │ [r1,g1,b1,a1] [...] [r45...] │ │
    │ │  180 floats on GPU          │ │
    │ └─────────────────────────────┘ │
    │                                 │
    │ Atributo location 1 (vec4)      │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ GPU: Cria Index Buffer          │
    │                                 │
    │ glGenBuffers(1, &IBO)           │
    │ glBindBuffer(ELEMENT_ARRAY...)  │
    │ glBufferData(GL_STATIC_DRAW)    │
    │                                 │
    │ GPU MEMORY:                     │
    │ ┌─────────────────────────────┐ │
    │ │ IBO                         │ │
    │ │ [0,1,2] [3,4,5] ... [42,43] │ │
    │ │  45 uints on GPU            │ │
    │ └─────────────────────────────┘ │
    │                                 │
    │ GL_ELEMENT_ARRAY_BUFFER        │
    │                                 │
    └─────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │ GPU: Cria VAO                   │
    │                                 │
    │ glGenVertexArrays(1, &VAO)      │
    │ glBindVertexArray(VAO)          │
    │                                 │
    │ Vincula:                        │
    │ - VBO_NDC com location 0        │
    │ - VBO_Color com location 1      │
    │ - IBO com ELEMENT_ARRAY_BUFFER  │
    │                                 │
    │ return VAO_ID                   │
    │                                 │
    └─────────────────────────────────┘
```

## 7️⃣ Fase 7: Renderização

```
         main.cpp - Loop Principal
            ↓
    glBindVertexArray(vertex_array_object_id)
            ↓
    glDrawElements(
        GL_TRIANGLES,    // Modo
        num_indices=45,  // 45 índices
        GL_UNSIGNED_INT, // Tipo
        0                // Offset
    )
            ↓
    ┌─────────────────────────────────────────┐
    │         GPU PIPELINE                    │
    ├─────────────────────────────────────────┤
    │                                         │
    │  Para cada triângulo (3 vértices):     │
    │                                         │
    │  1. Vertex Shader roda 3×                │
    │     - Entrada: (x,y,z,w), (r,g,b,a)   │
    │     - Saída: gl_Position, cor          │
    │                                         │
    │  2. Rasterizer cria fragmentos         │
    │     - Cobre o interior do triângulo    │
    │     - Com "flat": mesma cor para todos │
    │                                         │
    │  3. Fragment Shader roda N× (fragmentos)│
    │     - Entrada: cor (constante)         │
    │     - Saída: cor final                 │
    │                                         │
    │  4. Framebuffer atualiza pixels         │
    │     - Pixel ← cor do fragmento         │
    │                                         │
    │  Repete para os 15 triângulos:          │
    │  tri[0] com cor1, tri[1] com cor2, ... │
    │                                         │
    └─────────────────────────────────────────┘
            ↓
    ┌─────────────────────────────────┐
    │      RESULTADO NA TELA           │
    │                                 │
    │   ┌───────────────────────────┐  │
    │   │  ╱╲    ╱╲   ╱╲            │  │
    │   │ ╱▓ ╲  ╱█ ╲ ╱▒ ╲           │  │
    │   │╱───╲╱───╲╱───╲            │  │
    │   │▓▓▓▓▓█████▒▒▒▒▒            │  │
    │   │▓▓▓▓▓█████▒▒▒▒▒            │  │
    │   │▓▓▓▓▓█████▒▒▒▒▒            │  │
    │   │ ╲╓╱╲╓╱╲╓╱╲╓╱             │  │
    │   │  ╲╱  ╲╱  ╲╱              │  │
    │   │                           │  │
    │   │  15 Triângulos Coloridos  │  │
    │   │  Low Poly Art ✓           │  │
    │   │                           │  │
    │   └───────────────────────────┘  │
    │                                 │
    └─────────────────────────────────┘
```

## 📊 Resumo Visual da Transformação

```
ENTRADA                 PROCESSAMENTO              SAÍDA
─────────────────────────────────────────────────────────

Imagem PNG              [Python]                vertices.txt
    ↓                   • Máscaras               colors.txt
    │                   • Triangulação          triangles.txt
    │                   • Cores médias              ↓
    │                   • Normalização          [C++]
    │                                           • VBOs
    │                                           • VAO
    │                                           • Shaders
    │                                               ↓
    └───────────────────────────────────────────────────→
                     Triângulos Coloridos
                        (Tela)
```

## 🔄 Loop de Dados

```
       ┌──────────────────────┐
       │  vertices.txt (45)   │
       └──────────────────────┘
                ↓ (carregado em)
       ┌──────────────────────┐
       │    GPU: VBO_NDC      │
       │ 180 floats (GPU mem) │
       └──────────────────────┘
                ↓
       ┌──────────────────────┐
       │  Vertex Shader (3×)  │
       │ vec4 NDC_coeffs      │
       └──────────────────────┘
                ↓
       ┌──────────────────────┐
       │   Rasterizer         │
       │ Cria fragmentos      │
       └──────────────────────┘
                ↓
       ┌──────────────────────┐
       │ Fragment Shader (N×) │
       │ Cora final           │
       └──────────────────────┘
                ↓
       ┌──────────────────────┐
       │   Framebuffer        │
       │ Pixels na Tela       │
       └──────────────────────┘
```

Este é o fluxo completo da extração até a renderização! ✨

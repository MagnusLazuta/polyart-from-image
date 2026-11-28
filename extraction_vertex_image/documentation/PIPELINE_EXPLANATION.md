# Pipeline de Extraction Vertex Image - Explicação Detalhada

## 📋 Visão Geral

O `extraction_vertex_image` é um sistema completo para converter imagens com máscaras desenhadas manualmente em geometria 3D otimizada para renderização em OpenGL. O pipeline transforma desenhos livres em arte poligonal com efeito "Low Poly Art".

```
Imagem (PNG/JPG)
    ↓
[image_mask_tool.py] - Interface interativa
    ├─ Cria múltiplas máscaras por clique
    ├─ Visualiza em tempo real
    └─ Triangula as máscaras com Delaunay
    ↓
[export_geometry.py] - Exporta para OpenGL
    ├─ Duplica vértices (3 por triângulo)
    ├─ Calcula cores médias
    ├─ Normaliza coordenadas NDC
    └─ Gera 4 arquivos de texto
    ↓
Output Files
├─ vertices.txt (coordenadas x, y, z, w)
├─ triangles.txt (índices dos vértices)
├─ colors.txt (cores RGBA por vértice)
└─ triangle_colors.txt (cores por triângulo - backup)
    ↓
[C++ OpenGL] - Renderização
    ├─ load_triangles.cpp (carrega arquivos)
    ├─ Shaders (renderizam com cores)
    └─ Resultado final na tela
```

---

## 🔧 Componente 1: image_mask_tool.py

### Propósito
Interface interativa para criar múltiplas máscaras sobre uma imagem, com sistema de triangulação integrado.

### Classes Principais

#### 1.1 TriangulatedMask
```python
class TriangulatedMask:
    mask_id: int                  # Identificador único da máscara
    contour_points: np.ndarray    # Pontos do contorno (Nx2)
    triangles: np.ndarray         # Triângulos (Mx3, indices)
```

**Responsabilidade:**
- Armazena informações de UMA máscara triangulada
- `contour_points`: Pontos que definem o polígono (clicados pelo usuário)
- `triangles`: Resultado da triangulação Delaunay aplicada aos pontos

**Exemplo:**
```
Usuário clica 5 pontos → contour_points = [(100,100), (200,150), (180,250), (100,200), (80,120)]
Triangulação aplica Delaunay → triangles = [[0,1,2], [2,3,4], [4,0,2]]
```

---

#### 1.2 TriangulationManager
```python
class TriangulationManager:
    masks: List[np.ndarray]                    # Máscaras binárias (OpenCV)
    mask_colors: List[Tuple[int,int,int]]      # Cores RGB para visualização
    mask_original_points: List[List[Tuple]]    # Pontos clicados pelo usuário
    triangulated_masks: List[TriangulatedMask] # Máscaras após triangulação
```

**Responsabilidade:**
- Gerencia TODAS as máscaras
- Coordena o pipeline de triangulação
- Comunica com `export_geometry.py`

### Pipeline de Funções (image_mask_tool.py)

#### Fase 1: Inicialização
```python
def __init__(self, image_path):
    self.image = cv2.imread(image_path)
    self.masks = []              # Lista de máscaras criadas
    self.mask_colors = []        # Cores de cada máscara
    self.current_points = []     # Pontos sendo adicionados AGORA
    self.mode = 'view'          # Estados: 'view', 'edit', 'triangulation'
```

**O que acontece:**
1. Carrega imagem PNG/JPG com `cv2.imread()`
2. Cria interface gráfica com `cv2.namedWindow()`
3. Inicializa listas vazias para máscaras
4. Aguarda entrada do usuário

#### Fase 2: Edição de Máscara (Modo EDIÇÃO - [e])
```python
def update_display(self):
    """Desenha a imagem + máscaras + pontos atuais"""
    display = self.image.copy()
    
    # Desenha máscaras já criadas com overlay
    for i, mask in enumerate(self.masks):
        color = self.mask_colors[i]
        # Cria um overlay semi-transparente
        display[mask > 0] = cv2.addWeighted(
            display[mask > 0], 0.7,
            np.full_like(display[mask > 0]), 0.3, 0) * color
```

**Quando usuário pressiona [p]:**
1. Adiciona posição do mouse à lista `current_points`
2. Desenha círculo pequeno (ponto adicionado)
3. Desenha linhas conectando pontos consecutivos
4. Mostra linha pontilhada do último ponto ao primeiro

**Visualização:**
```
Ponto 1 (100, 100) ------ Ponto 2 (200, 150)
                    |
                    |
                    Ponto 3 (150, 200)
```

#### Fase 3: Finalização de Máscara ([f] ou [ENTER])
```python
def finalize_current_mask(self):
    """Cria máscara binária a partir dos pontos"""
    # 1. Converte pontos em polígono numpy
    points = np.array(self.current_points, dtype=np.int32)
    
    # 2. Cria máscara binária vazia
    mask = np.zeros(self.image.shape[:2], dtype=np.uint8)
    
    # 3. Preenche o polígono com branco (255)
    cv2.fillPoly(mask, [points], 255)
    
    # 4. MASCARA COMPLEMENTAR: Remove áreas já cobertas
    combined_mask = np.zeros_like(mask)
    for existing_mask in self.masks:
        combined_mask = cv2.bitwise_or(combined_mask, existing_mask)
    
    # Apenas a parte NOVA da máscara é mantida
    new_mask = cv2.bitwise_and(mask, cv2.bitwise_not(combined_mask))
    
    # 5. Armazena
    self.masks.append(new_mask)
    self.mask_colors.append(self._get_next_color())
    self.mask_original_points.append(self.current_points)
```

**Resultado:**
- Máscara é armazenada como matriz binária (0 ou 255)
- Cor é atribuída automaticamente
- Pontos originais são salvos para triangulação posterior

#### Fase 4: Modo Triangulação ([t])
```python
def run(self):
    if key == ord('t'):
        self.mode = 'triangulation'
        self.triangulation_manager = TriangulationManager(
            self.masks, 
            self.mask_colors,
            self.mask_original_points
        )
        
        # PIPELINE DE TRIANGULAÇÃO:
        # 1. Extrai contornos
        self.triangulation_manager.extract_all_contours()
        
        # 2. Detecta pontos compartilhados (merge de pontos próximos)
        self.triangulation_manager.detect_shared_points()
        
        # 3. Aplica triangulação Delaunay
        self.triangulation_manager.triangulate_all()
```

---

### TriangulationManager - Detalhado

#### extract_all_contours()
```python
def extract_all_contours(self):
    """Extrai pontos do contorno de cada máscara"""
    for idx, mask in enumerate(self.masks):
        # Opção 1: Usar pontos originais (clicados pelo usuário)
        if idx < len(self.mask_original_points):
            contour_points = np.array(
                self.mask_original_points[idx],
                dtype=np.int32
            )
        # Opção 2: Fallback para extração automática
        else:
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
            )
            contour_points = contours[0].reshape(-1, 2)
        
        # Cria TriangulatedMask
        tri_mask = TriangulatedMask(idx, contour_points)
        self.triangulated_masks.append(tri_mask)
```

**Entrada:** Máscara binária (zeros e uns)  
**Saída:** Array de pontos (x, y) que formam o contorno

#### detect_shared_points()
```python
def detect_shared_points(self):
    """Detecta e funde pontos de máscaras diferentes que estão próximos"""
    from scipy.spatial import cKDTree
    
    # 1. Coleta TODOS os pontos de TODAS as máscaras
    all_points = []
    for tri_mask in self.triangulated_masks:
        all_points.extend(tri_mask.contour_points)
    
    # 2. Constrói árvore KD para busca espacial O(log n)
    tree = cKDTree(all_points)
    
    # 3. Agrupa pontos próximos (distance < 5 pixels)
    pares = tree.query_pairs(r=5)
    
    # 4. Usa Union-Find para conectar grupos
    parent = list(range(len(all_points)))
    
    def find(x):
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]
    
    def union(x, y):
        px, py = find(x), find(y)
        if px != py:
            parent[px] = py
    
    # 5. Funde pontos próximos em grupos
    for (i, j) in pares:
        if pertence_a_mascaras_diferentes(i, j):
            union(i, j)
    
    # 6. Recalcula pontos globais unificados
    self.global_points = calcular_centroides_grupos(all_points, parent)
```

**Exemplo:**
```
Máscara A tem ponto em (100.2, 200.1)
Máscara B tem ponto em (100.8, 199.9)
Distância = 0.8 pixels < 5 pixels

→ Pontos são FUNDIDOS no centróide (100.5, 200.0)
→ Ambas as máscaras agora compartilham este ponto
→ Garante continuidade entre máscaras vizinhas
```

#### triangulate_all()
```python
def triangulate_all(self):
    """Aplica triangulação Delaunay a cada máscara"""
    for tri_mask in self.triangulated_masks:
        # 1. Aplica Delaunay aos pontos do contorno
        try:
            delaunay = Delaunay(tri_mask.contour_points)
        except:
            print(f"Erro na triangulação da máscara {tri_mask.mask_id}")
            continue
        
        # 2. FILTRA triângulos
        # Apenas mantém triângulos cujo centróide está dentro da máscara
        valid_triangles = []
        mask_array = self.masks[tri_mask.mask_id]
        
        for simplex in delaunay.simplices:  # simplex = [idx_v1, idx_v2, idx_v3]
            v1, v2, v3 = tri_mask.contour_points[simplex]
            
            # Calcula centróide do triângulo
            cx = (v1[0] + v2[0] + v3[0]) / 3
            cy = (v1[1] + v2[1] + v3[1]) / 3
            
            # Verifica se centróide está dentro da máscara
            if 0 <= int(cx) < mask_array.shape[1] and \
               0 <= int(cy) < mask_array.shape[0] and \
               mask_array[int(cy), int(cx)] > 0:
                valid_triangles.append(simplex)
        
        # 3. Armazena triângulos válidos
        tri_mask.triangles = np.array(valid_triangles)
```

**Visualização da Filtragem:**
```
Delaunay gera TODOS os triângulos possíveis
├─ Triângulo 1: centróide DENTRO da máscara ✓ MANTÉM
├─ Triângulo 2: centróide DENTRO da máscara ✓ MANTÉM
├─ Triângulo 3: centróide FORA da máscara ✗ DESCARTA
└─ Triângulo 4: centróide DENTRO da máscara ✓ MANTÉM

Resultado: Apenas triângulos que preenchem a área
```

---

## 📤 Componente 2: export_geometry.py

### Propósito
Converte a estrutura de triangulação em 4 arquivos de texto prontos para uso em OpenGL.

### Função Principal: export_triangulation_data()

```python
def export_triangulation_data(
    triangulation_manager,   # Contém todas as máscaras trianguladas
    original_image,          # Imagem original para cores
    output_path              # Onde salvar os arquivos
)
```

### Pipeline Passo a Passo

#### Passo 1: Duplicação de Vértices
```python
# Estratégia: CADA triângulo tem seus próprios 3 vértices (duplicados)
# Isso garante que cada triângulo pode ter sua própria cor uniforme

export_vertices = []
export_colors = []
export_triangles = []

for tri_mask in triangulation_manager.triangulated_masks:
    for triangle_indices in tri_mask.triangles:
        # triangle_indices = [idx_v1, idx_v2, idx_v3]
        pts = tri_mask.contour_points[triangle_indices]  # 3 pontos
        
        # DUPLICA os 3 vértices
        v1 = pts[0]  # (x1, y1)
        v2 = pts[1]  # (x2, y2)
        v3 = pts[2]  # (x3, y3)
        
        export_vertices.append(v1)
        export_vertices.append(v2)
        export_vertices.append(v3)
        
        # Índices sequenciais para este triângulo
        base_idx = len(export_triangles) * 3
        export_triangles.append([base_idx, base_idx+1, base_idx+2])
```

**Resultado:**
```
Entrada: 52 vértices únicos, 15 triângulos
Saída: 45 vértices (15 × 3), 15 triângulos
Cada triângulo tem seus PRÓPRIOS 3 vértices
```

#### Passo 2: Cálculo de Cores (Low Poly Art)
```python
# Para cada triângulo, calcula cor média da imagem original

for triangle_indices in tri_mask.triangles:
    pts = tri_mask.contour_points[triangle_indices]
    
    # 1. Cria máscara binária APENAS deste triângulo
    tri_mask_img = np.zeros(original_image.shape[:2], dtype=np.uint8)
    cv2.fillPoly(tri_mask_img, [pts.astype(np.int32)], 255)
    
    # 2. Extrai APENAS os pixels dentro do triângulo
    masked_pixels = cv2.bitwise_and(
        original_image, original_image, mask=tri_mask_img
    )
    
    # 3. Calcula média dos pixels válidos
    pixels_in_triangle = masked_pixels[tri_mask_img > 0]
    if len(pixels_in_triangle) > 0:
        avg_color = pixels_in_triangle.mean(axis=0)
        r = avg_color[2] / 255.0  # BGR para RGB
        g = avg_color[1] / 255.0
        b = avg_color[0] / 255.0
    else:
        r, g, b = 1.0, 1.0, 1.0  # Fallback: branco
    
    # 4. ATRIBUI A MESMA COR aos 3 vértices duplicados
    export_colors.append([r, g, b, 1.0])  # v1
    export_colors.append([r, g, b, 1.0])  # v2
    export_colors.append([r, g, b, 1.0])  # v3
```

**Visualização:**
```
Imagem Original:
┌─────────────────┐
│  ╱╲ (pixels     │
│ ╱  ╲  R:200     │
│╱────╲  G:100    │ → Média: (200, 100, 80)
│      B:80)      │
└─────────────────┘

Triângulo Exportado:
v1: (x1, y1) cor(200, 100, 80)
v2: (x2, y2) cor(200, 100, 80)  ← MESMA cor
v3: (x3, y3) cor(200, 100, 80)
```

#### Passo 3: Cálculo de Bounding Box e Escala
```python
# Problema: Imagens têm resoluções diferentes
# Solução: Centralizar e escalar para ocupar quase toda a tela

# 1. Encontra min/max
xs = [v[0] for v in export_vertices]
ys = [v[1] for v in export_vertices]
min_x, max_x = min(xs), max(xs)
min_y, max_y = min(ys), max(ys)

# 2. Calcula centro e range
center_x = (min_x + max_x) / 2.0
center_y = (min_y + max_y) / 2.0
range_x = max_x - min_x
range_y = max_y - min_y

# 3. Calcula escala (cada eixo independentemente)
# Objetivo: ocupar 90% da tela [-0.9, 0.9]
scale_x = 0.9 / range_x if range_x > 0 else 1.0
scale_y = 0.9 / range_y if range_y > 0 else 1.0

print(f"Original: [{min_x:.3f}, {max_x:.3f}] x [{min_y:.3f}, {max_y:.3f}]")
print(f"Escala: {scale_x:.3f} x {scale_y:.3f}")
```

**Exemplo:**
```
Entrada: X em [0, 100], Y em [0, 200]
Centro: (50, 100)
Range: 100 x 200
Escala: 0.9/100 = 0.009 para X
        0.9/200 = 0.0045 para Y

Transformação: (x, y) → (centered) → (scaled * 2.0 para NDC)
Saída: Tela cheia [-0.9, 0.9] em ambos os eixos
```

#### Passo 4: Conversão para NDC
```python
# NDC = Normalized Device Coordinates [-1, 1]
# Usado diretamente no gl_Position do vertex shader

for x, y in export_vertices:
    # 1. Centraliza
    centered_x = (x - center_x) * scale_x
    centered_y = (y - center_y) * scale_y
    
    # 2. Converte para NDC
    ndc_x = centered_x * 2.0
    ndc_y = centered_y * 2.0
    
    # 3. Escreve no arquivo (z=0 para 2D, w=1 para homogêneas)
    vertices_file.write(f"{ndc_x:.6f} {ndc_y:.6f} 0.0 1.0\n")
```

#### Passo 5: Escrita dos Arquivos
```python
# vertices.txt
-0.771429 -0.675000 0.0 1.0
-0.321429 -0.787500 0.0 1.0
-0.900000 -0.900000 0.0 1.0
...

# triangles.txt
0 1 2
3 4 5
6 7 8
...

# colors.txt
0.344708 0.397273 0.094741 1.000000
0.344708 0.397273 0.094741 1.000000
0.344708 0.397273 0.094741 1.000000
0.350540 0.413512 0.088084 1.000000
...

# triangle_colors.txt (backup, uma cor por triângulo)
0.344708 0.397273 0.094741 1.000000
0.350540 0.413512 0.088084 1.000000
...
```

---

## 📁 Componente 3: Arquivos de Saída

### vertices.txt
```
# Total de vértices: 45
# Formato: x y z w (coordenadas homogêneas NDC)
-0.771429 -0.675000 0.0 1.0
-0.321429 -0.787500 0.0 1.0
-0.900000 -0.900000 0.0 1.0
```

**Características:**
- 4 componentes: X, Y, Z, W
- Coordenadas NDC (Normalized Device Coordinates)
- Z = 0.0 (2D)
- W = 1.0 (coordenadas homogêneas)
- Usadas diretamente em `gl_Position` no vertex shader
- **3 vértices por triângulo** (duplicados)

### triangles.txt
```
# Total de triângulos: 15
# Formato: v1 v2 v3 (índices base-0)
0 1 2
3 4 5
6 7 8
```

**Características:**
- Índices sequenciais (0, 1, 2, 3, 4, 5, ...)
- Cada linha = 1 triângulo (3 índices)
- Triângulo N usa vértices N×3, N×3+1, N×3+2
- Ordem anti-horária (compatível com GL_CCW)

### colors.txt
```
# Total de cores: 45
# Formato: r g b a (RGBA normalizados [0-1])
0.344708 0.397273 0.094741 1.000000
0.344708 0.397273 0.094741 1.000000
0.344708 0.397273 0.094741 1.000000
```

**Características:**
- 4 componentes: R, G, B, A
- Valores normalizados [0.0, 1.0]
- **3 cores iguais por triângulo** (uma para cada vértice duplicado)
- Alpha sempre 1.0 (opaco)
- Atributo de localização 1 no vertex shader

### triangle_colors.txt (Backup)
```
# Total de cores: 15
# Formato: r g b a (RGBA normalizados [0-1])
0.344708 0.397273 0.094741 1.000000
0.350540 0.413512 0.088084 1.000000
```

**Características:**
- Uma cor por triângulo (não por vértice)
- Mantido para compatibilidade/debug
- Não é usado pelo carregador atual

---

## 🎨 Componente 4: Shaders (C++)

### shader_vertex.glsl
```glsl
#version 330 core

layout (location = 0) in vec4 NDC_coefficients;  // Vértices
layout (location = 1) in vec4 color_coefficients; // Cores

flat out vec4 cor_interpolada_pelo_rasterizador;  // flat = sem interpolação!

void main()
{
    gl_Position = NDC_coefficients;  // Direto para NDC (sem transformações)
    cor_interpolada_pelo_rasterizador = color_coefficients;
}
```

**Key Points:**
- `location 0`: Vértices (4 floats)
- `location 1`: Cores (4 floats)
- `flat`: Qualificador CRÍTICO - evita interpolação de cor
- Sem transformações (view/projection) - vértices já em NDC

### shader_fragment.glsl
```glsl
#version 330 core

flat in vec4 cor_interpolada_pelo_rasterizador;  // flat = sem interpolação!
out vec4 color;

void main()
{
    color = cor_interpolada_pelo_rasterizador;  // Cor uniforme por triângulo
}
```

**Key Points:**
- Recebe cor via `flat` qualifier
- Todos os fragmentos do triângulo recebem a mesma cor
- Resultado: Triângulo com cor uniforme (efeito "flat shading")

---

## 🔗 Componente 5: C++ Loader (load_triangles.cpp)

### LoadTriangles()
```cpp
GLuint LoadTriangles(
    const char* base_path,      // Diretório com os .txt
    GLsizei &num_indices,       // Saída: número de índices
    GLenum &type_indices        // Saída: tipo (GL_UNSIGNED_INT)
)
```

### Pipeline

#### 1. Carrega vertices.txt
```cpp
std::vector<GLfloat> ndc_coefficients;

while (std::getline(vertices_in, line)) {
    if (line.empty() || line[0] == '#') continue;  // Pula comentários
    
    float x, y, z, w;
    iss >> x >> y >> z >> w;
    
    ndc_coefficients.push_back(x);
    ndc_coefficients.push_back(y);
    ndc_coefficients.push_back(z);
    ndc_coefficients.push_back(w);
}
```

**Resultado:** `ndc_coefficients = [x1, y1, z1, w1, x2, y2, z2, w2, ...]`

#### 2. Carrega colors.txt
```cpp
std::vector<GLfloat> color_coefficients;

while (std::getline(colors_in, line)) {
    if (line.empty() || line[0] == '#') continue;
    
    float r, g, b, a;
    iss >> r >> g >> b >> a;
    
    color_coefficients.push_back(r);
    color_coefficients.push_back(g);
    color_coefficients.push_back(b);
    color_coefficients.push_back(a);
}
```

**Resultado:** `color_coefficients = [r1, g1, b1, a1, r2, g2, b2, a2, ...]`

#### 3. Carrega triangles.txt
```cpp
std::vector<GLuint> indices;

while (std::getline(triangles_in, line)) {
    if (line.empty() || line[0] == '#') continue;
    
    unsigned int v1, v2, v3;
    iss >> v1 >> v2 >> v3;
    
    indices.push_back(v1);
    indices.push_back(v2);
    indices.push_back(v3);
}
```

**Resultado:** `indices = [v1_tri1, v2_tri1, v3_tri1, v1_tri2, v2_tri2, v3_tri2, ...]`

#### 4. Cria VBO de Vértices
```cpp
GLuint VBO_NDC_coefficients_id;
glGenBuffers(1, &VBO_NDC_coefficients_id);
glBindBuffer(GL_ARRAY_BUFFER, VBO_NDC_coefficients_id);
glBufferData(
    GL_ARRAY_BUFFER,
    ndc_coefficients.size() * sizeof(GLfloat),
    ndc_coefficients.data(),
    GL_STATIC_DRAW
);

// Configura atributo de localização 0
glVertexAttribPointer(0, 4, GL_FLOAT, GL_FALSE, 0, 0);
glEnableVertexAttribArray(0);
```

**GPU Memory:**
```
VBO_NDC:
[x1, y1, z1, w1] [x2, y2, z2, w2] [x3, y3, z3, w3] ...
 45 floats total (15 triângulos × 3 vértices × 4 componentes)
```

#### 5. Cria VBO de Cores
```cpp
GLuint VBO_color_coefficients_id;
glGenBuffers(1, &VBO_color_coefficients_id);
glBindBuffer(GL_ARRAY_BUFFER, VBO_color_coefficients_id);
glBufferData(
    GL_ARRAY_BUFFER,
    color_coefficients.size() * sizeof(GLfloat),
    color_coefficients.data(),
    GL_STATIC_DRAW
);

// Configura atributo de localização 1
glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 0, 0);
glEnableVertexAttribArray(1);
```

**GPU Memory:**
```
VBO_Color:
[r1, g1, b1, a1] [r1, g1, b1, a1] [r1, g1, b1, a1] [r2, g2, b2, a2] ...
 45 floats total (15 triângulos × 3 vértices × 4 componentes)
```

#### 6. Cria IBO (Index Buffer)
```cpp
GLuint indices_id;
glGenBuffers(1, &indices_id);
glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, indices_id);
glBufferData(
    GL_ELEMENT_ARRAY_BUFFER,
    indices.size() * sizeof(GLuint),
    indices.data(),
    GL_STATIC_DRAW
);
```

**GPU Memory:**
```
IBO:
[0, 1, 2] [3, 4, 5] [6, 7, 8] ...
 45 uints total
```

#### 7. Retorna VAO
```cpp
return vertex_array_object_id;
```

---

## 🎬 Rendering Pipeline (main.cpp)

### Setup
```cpp
GLuint vertex_array_object_id = LoadTriangles("../../planta_result/", num_indices, type_indices);
```

### Renderização no Loop
```cpp
while (!glfwWindowShouldClose(window)) {
    glBindVertexArray(vertex_array_object_id);
    
    // Desenha todos os triângulos
    glDrawElements(
        GL_TRIANGLES,           // Modo: triângulos
        num_indices,            // 45 (15 triângulos × 3)
        type_indices,           // GL_UNSIGNED_INT
        0                       // Offset no IBO
    );
    
    glBindVertexArray(0);
}
```

### O que Acontece na GPU
```
Para cada vértice i em [0, 44]:
    1. Vertex Shader roda com:
       - NDC_coefficients[i × 4 : (i+1) × 4]
       - color_coefficients[i × 4 : (i+1) × 4]
    
    2. Rasterizer interpola para fragmentos
       - Com "flat": todos os fragmentos do triângulo recebem a mesma cor
    
    3. Fragment Shader roda para cada fragmento:
       - Recebe cor uniforme
       - Outputa cor final para framebuffer

Resultado: 15 triângulos coloridos na tela
```

---

## 📊 Fluxo de Dados Completo

```
Usuário clica pontos
         ↓
image_mask_tool.py cria máscara
         ↓
TriangulationManager.extract_all_contours()
         ↓
TriangulationManager.detect_shared_points()
         ↓
TriangulationManager.triangulate_all()
         ↓
export_geometry.py:
  - Duplica vértices (3 por triângulo)
  - Calcula cores médias
  - Escala e normaliza
  - Gera 3 arquivos
         ↓
vertices.txt, colors.txt, triangles.txt
         ↓
load_triangles.cpp:
  - Cria VBOs
  - Cria VAO
  - Retorna VAO ID
         ↓
main.cpp renderiza com glDrawElements()
         ↓
Shaders processam (flat qualifier garante cor uniforme)
         ↓
Triângulos coloridos aparecem na tela ✓
```

---

## 🎯 Resumo das Responsabilidades

| Arquivo | Responsabilidade |
|---------|-----------------|
| `image_mask_tool.py` | Interface, máscaras, triangulação |
| `export_geometry.py` | Conversão para OpenGL, normalização |
| `shader_vertex.glsl` | Pass-through de vértices e cores |
| `shader_fragment.glsl` | Atribui cor final aos fragmentos |
| `load_triangles.cpp` | Carrega arquivos, cria GPU buffers |
| `main.cpp` | Renderização com glDrawElements() |

---

## 🔑 Conceitos-Chave

### 1. Vértices Duplicados
Cada triângulo tem seus próprios 3 vértices (pode haver duplicação espacial). Isso permite que cada triângulo tenha cor uniforme.

### 2. Flat Qualifier
```glsl
flat out vec4 cor;  // Sem interpolação!
```
Evita que cores sejam interpoladas entre vértices do triângulo. Resultado: triângulo com cor uniforme.

### 3. NDC (Normalized Device Coordinates)
Coordenadas em [-1, 1] usadas diretamente em `gl_Position`. Sem transformações view/projection necessárias.

### 4. Low Poly Art
Cada triângulo recebe cor = média dos pixels da imagem original dentro dele. Cria efeito artístico.

### 5. Escala Automática
Geometria é automaticamente centralizada e escalonada para ocupar 90% da tela. Funciona com qualquer resolução de imagem.

---

## ✅ Checklist de Funcionamento

```
☑ Imagem carregada com cv2.imread()
☑ Máscaras criadas via interface Python
☑ Triangulação Delaunay aplicada
☑ Vértices duplicados (3 por triângulo)
☑ Cores médias calculadas
☑ Coordenadas normalizadas para NDC
☑ Arquivos .txt gerados corretamente
☑ VBOs criados na GPU
☑ VAO configurado com atributos
☑ Shaders compilados com "flat" qualifier
☑ glDrawElements() renderiza corretamente
☑ Triângulos aparecem coloridos na tela ✓
```

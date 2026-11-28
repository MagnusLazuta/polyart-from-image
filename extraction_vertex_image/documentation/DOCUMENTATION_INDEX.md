# 📚 Documentation Index - extraction_vertex_image

Bem-vindo à documentação completa do pipeline de extraction_vertex_image! Esta pasta contém tudo o que você precisa entender para usar, modificar e estender o sistema.

## 📖 Documentos Disponíveis


### 1. **README_MASK_TOOL.md** 🎮 
   - Documentação completa da ferramenta Python
   - Modo a modo (Visualização, Edição, Triangulação)
   - Sistema de máscaras complementares
   - Dicas de uso e exemplos
   - **Melhor para:** Usar a ferramenta
   - **Tempo de leitura:** 30 minutos

### 2. **PIPELINE_EXPLANATION.md** 🔬 (DETALHADO)
   - Explicação técnica completa de TUDO
   - Cada função, cada classe, cada transformação
   - Código comentado
   - Estruturas de dados
   - **Melhor para:** Entender profundamente, modificar código
   - **Tempo de leitura:** 1-2 horas

### 3. **DATA_FLOW.md** 📊 (VISUAL)
   - Diagramas ASCII de todas as fases
   - Fluxo de dados passo a passo
   - Visualização de transformações
   - Memória GPU
   - **Melhor para:** Aprender visualmente
   - **Tempo de leitura:** 30 minutos

### 4. **DOCUMENTATION_INDEX.md** 📍 (ESTE ARQUIVO)
   - Mapa de todos os documentos
   - Como navegar a documentação


## 📁 Estrutura de Arquivos

```
extraction_vertex_image/
├── image_mask_tool.py           # Interface interativa Python
├── export_geometry.py            # Exportador para OpenGL
├── requirements.txt              # pip install -r requirements.txt
├── output/                       # Resultados da exportação
│   ├── vertices.txt             # 45 vértices (NDC)
│   ├── triangles.txt            # 15 triângulos (índices)
│   ├── colors.txt               # 45 cores (RGBA)
│   └── triangle_colors.txt      # Backup (15 cores)
│
└── 📚 DOCUMENTAÇÃO
    ├── QUICK_REFERENCE.md               # ⚡ Início rápido
    ├── README_MASK_TOOL.md              # 🎮 Como usar
    ├── PIPELINE_EXPLANATION.md          # 🔬 Técnico completo
    ├── DATA_FLOW.md                     # 📊 Diagramas visuais
    └── DOCUMENTATION_INDEX.md           # 📍 Este arquivo
```

---

## 🔑 Conceitos Fundamentais

| Conceito | Definição | Localização |
|----------|-----------|-------------|
| **Máscara Complementar** | Nova máscara não sobrepõe as antigas | README_MASK_TOOL.md, PIPELINE_EXPLANATION.md |
| **Delaunay** | Triangulação que maximiza ângulos mínimos | DATA_FLOW.md (Fase 4), PIPELINE_EXPLANATION.md |
| **Vértices Duplicados** | Cada triângulo tem seus próprios 3 vértices | QUICK_REFERENCE.md, PIPELINE_EXPLANATION.md (Fase 5) |
| **Flat Qualifier** | Shader sem interpolação de cor | README_MASK_TOOL.md, PIPELINE_EXPLANATION.md |
| **Low Poly Art** | Cores = média dos pixels originais | QUICK_REFERENCE.md, PIPELINE_EXPLANATION.md |
| **NDC** | Normalized Device Coordinates [-1,1] | PIPELINE_EXPLANATION.md (Fase 5) |

---

## 🎬 Pipeline em Passo a Passo

```
Fase 1: Captura       → Usuário clica pontos
                          ↓
Fase 2: Máscara       → Python cria máscara binária
                          ↓
Fase 3: Triangulação  → TriangulationManager aplica Delaunay
                          ↓
Fase 4: Exportação    → export_geometry.py exporta
                          ↓
Fase 5: Carregamento  → load_triangles.cpp carrega em GPU
                          ↓
Fase 6: Shaders       → Vertex + Fragment shaders processam
                          ↓
Fase 7: Renderização  → glDrawElements() renderiza
```

📍 Veja cada fase em detalhes em **DATA_FLOW.md**

---

## 🔍 Encontrar Informações Específicas

### "Quero saber como funciona..."

| Tópico | Documento | Seção |
|--------|-----------|-------|
| Criar uma máscara | README_MASK_TOOL.md | "Criando Máscaras" |
| Triangulação | PIPELINE_EXPLANATION.md | "TriangulationManager.triangulate_all()" |
| Cálculo de cores | PIPELINE_EXPLANATION.md | "Passo 2: Cálculo de Cores" |
| Shaders | PIPELINE_EXPLANATION.md | "Componente 4: Shaders" |
| GPU Buffers | PIPELINE_EXPLANATION.md | "Componente 5: C++ Loader" |
| Renderização | DATA_FLOW.md | "Fase 7" |
| Formato dos arquivos | QUICK_REFERENCE.md | "Arquivos de Saída" |

### "Estou com erro..."

| Erro | Solução | Documento |
|------|---------|-----------|
| "Arquivo não encontrado" | Verificar caminho | QUICK_REFERENCE.md → Troubleshooting |
| Nada renderiza | Verificar cores.txt | QUICK_REFERENCE.md → Troubleshooting |
| Cores erradas | Normalização | PIPELINE_EXPLANATION.md → Passo 2 |
| Máscara desaparece | Modo complementar | README_MASK_TOOL.md → Máscaras Complementares |

---

## 📊 Cheat Sheet - Arquivos de Saída

```
vertices.txt:
─────────────
45 linhas
Formato: x y z w
Exemplo: -0.771429 -0.675000 0.0 1.0

triangles.txt:
──────────────
15 linhas
Formato: v1 v2 v3
Exemplo: 0 1 2

colors.txt:
───────────
45 linhas
Formato: r g b a
Exemplo: 0.344708 0.397273 0.094741 1.000000

Relação: 15 triângulos × 3 vértices = 45 vértices = 45 cores
```

---

## 🚀 Próximas Etapas

Após entender o sistema:

1. **Modificar cores** → Altere `export_geometry.py` linhas 50-70
2. **Mudar escala** → Modifique `export_geometry.py` linha 92
3. **Adicionar transformações** → Estenda `main.cpp` shaders
4. **Suportar novos formatos** → Customize `load_triangles.cpp`
5. **Otimizar performance** → Use geometry shaders

---

## 🔗 Arquivos Relacionados fora desta pasta

```
/src/
  ├── main.cpp                # Programa principal (load_triangles())
  ├── shader_vertex.glsl       # Com "flat out" para cores
  ├── shader_fragment.glsl     # Recebe cor sem interpolação
  └── load_triangles.cpp       # Carregador de arquivos .txt

/
  └── planta_result/           # Local onde salvar output/
```

---

## 📞 Quick Links

- **Interface Python:** `python3 image_mask_tool.py imagem.jpg`
- **Ver dados exportados:** `cat output/vertices.txt | head`
- **Recompile C++:** `cmake --build build`
- **Renderize:** `cmake --build build -- run`

---

## ✨ Resumo

Este sistema converte **desenhos livres em arte poligonal colorida**. 

```
Você desenha        Sistema triangula      OpenGL renderiza
    ↓                      ↓                      ↓
Máscaras          Delaunay + Cores       Triângulos coloridos
```

Cada fase é bem documentada:
- **Comece rápido:** QUICK_REFERENCE.md
- **Entenda tudo:** PIPELINE_EXPLANATION.md
- **Visualize:** DATA_FLOW.md
- **Use bem:** README_MASK_TOOL.md

---

**Bom estudo! 🎨✨**

*Última atualização: 2026-03-30*

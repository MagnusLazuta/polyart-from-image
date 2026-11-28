#!/usr/bin/env python3
"""
Módulo para exportar geometria, topologia e cores dos triângulos
no formato compatível com OpenGL
"""

def export_triangulation_data(triangulation_manager, original_image, output_path):
    """
    Exporta dados de triangulação no formato:
    - Vértices (x, y) normalizados
    - Topologia (índices dos triângulos)
    - Cores RGB por vértice (último vértice do triângulo recebe a cor)
    
    Formato de saída:
    - vertices.txt: lista de coordenadas (x, y) normalizadas [0-1]
    - triangles.txt: lista de índices (v1, v2, v3)
    - colors.txt: lista de cores RGB normalizadas [0-1] por vértice
    """
    import numpy as np
    import cv2
    from pathlib import Path
    
    output_dir = Path(output_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    h, w = original_image.shape[:2]
    export_vertices = []
    export_colors = []
    export_triangles = []
    
    print(f"\n{'='*70}")
    print("EXPORTANDO GEOMETRIA DA TRIANGULAÇÃO")
    print(f"{'='*70}")
    
    # Processa cada máscara
    for tri_mask in triangulation_manager.triangulated_masks:
        if tri_mask.triangles is None or len(tri_mask.triangles) == 0:
            continue
        
        points = tri_mask.contour_points
        
        # Processa triângulos - DUPLICA os 3 vértices para cada triângulo
        # para que cada um possa ter sua própria cor
        for triangle in tri_mask.triangles:
            pts = points[triangle].astype(np.int32)
            
            # Calcula cor média do triângulo
            tri_mask_img = np.zeros(original_image.shape[:2], dtype=np.uint8)
            cv2.fillPoly(tri_mask_img, [pts], 255)
            masked_pixels = cv2.bitwise_and(original_image, original_image, mask=tri_mask_img)
            pixels_in_triangle = masked_pixels[tri_mask_img > 0]
            
            if len(pixels_in_triangle) > 0:
                avg_color = pixels_in_triangle.mean(axis=0)
                # BGR para RGB e normaliza para [0, 1]
                r, g, b = avg_color[2] / 255.0, avg_color[1] / 255.0, avg_color[0] / 255.0
            else:
                r, g, b = 1.0, 1.0, 1.0
            
            # DUPLICA os 3 vértices do triângulo
            for pt in pts:
                x, y = int(pt[0]), int(pt[1])
                normalized_x = x / w
                normalized_y = 1.0 - (y / h)
                export_vertices.append((normalized_x, normalized_y))
                export_colors.append((r, g, b, 1.0))
            
            # Índices: cada triângulo usa 3 vértices consecutivos
            base_idx = len(export_triangles) * 3
            export_triangles.append((base_idx, base_idx + 1, base_idx + 2))

    # Calcula bounding box para centralizar e escalar cada eixo de forma
    # independente. Isso evita que geometrias muito estreitas fiquem quase
    # invisíveis na tela.
    if len(export_vertices) > 0:
        xs = [v[0] for v in export_vertices]
        ys = [v[1] for v in export_vertices]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        
        # Calcula centro e escala
        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0
        range_x = max_x - min_x
        range_y = max_y - min_y
        
        # Escala cada eixo separadamente para ocupar quase toda a tela.
        # Isso privilegia visibilidade sobre preservação estrita da proporção.
        scale_x = 0.9 / range_x if range_x > 0 else 1.0
        scale_y = 0.9 / range_y if range_y > 0 else 1.0
        
        print(f"\n📐 Bounding Box e Normalização:")
        print(f"   Original: [{min_x:.3f}, {max_x:.3f}] x [{min_y:.3f}, {max_y:.3f}]")
        print(f"   Centro: ({center_x:.3f}, {center_y:.3f})")
        print(f"   Range: {range_x:.3f} x {range_y:.3f}")
        print(f"   Escala aplicada: {scale_x:.3f} x {scale_y:.3f}")
    
    # Salva vértices
    vertices_file = output_dir / "vertices.txt"
    with open(vertices_file, 'w') as f:
        f.write(f"# Total de vértices: {len(export_vertices)}\n")
        f.write("# Formato: x y z w (coordenadas homogêneas NDC)\n")
        f.write("# z=0.0 (2D), w=1.0 (coordenadas homogêneas)\n")
        for x, y in export_vertices:
            # Centraliza e escala cada eixo independentemente.
            centered_x = (x - center_x) * scale_x
            centered_y = (y - center_y) * scale_y

            # Converte para NDC [-1, 1]
            ndc_x = centered_x * 2.0
            ndc_y = centered_y * 2.0
            f.write(f"{ndc_x:.6f} {ndc_y:.6f} 0.0 1.0\n")
    
    # Salva triângulos
    triangles_file = output_dir / "triangles.txt"
    with open(triangles_file, 'w') as f:
        f.write(f"# Total de triângulos: {len(export_triangles)}\n")
        f.write("# Formato: v1 v2 v3 (índices base-0)\n")
        for v1, v2, v3 in export_triangles:
            f.write(f"{v1} {v2} {v3}\n")
    
    # Salva cores por vértice (3 cores por triângulo = 3 vértices duplicados)
    colors_file = output_dir / "colors.txt"
    with open(colors_file, 'w') as f:
        f.write(f"# Total de cores: {len(export_colors)}\n")
        f.write("# Formato: r g b a (RGBA normalizados [0-1])\n")
        f.write("# Uma cor por vértice (vértices são duplicados por triângulo)\n")
        for r, g, b, a in export_colors:
            f.write(f"{r:.6f} {g:.6f} {b:.6f} {a:.6f}\n")
    
    print(f"\n✓ Vértices exportados: {len(export_vertices)} (3 por triângulo)")
    print(f"✓ Triângulos exportados: {len(export_triangles)}")
    print(f"✓ Cores exportadas: {len(export_colors)} (uma por vértice)")
    print(f"\nArquivos salvos em: {output_dir.absolute()}")
    print(f"  - {vertices_file.name}")
    print(f"  - {triangles_file.name}")
    print(f"  - {colors_file.name}")
    print(f"{'='*70}\n")
    
    return vertices_file, triangles_file, colors_file

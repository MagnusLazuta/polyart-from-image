#!/usr/bin/env python3
"""
Ferramenta de criação de múltiplas máscaras por seleção de polígonos
Com sistema de triangulação Delaunay
"""

import cv2
import numpy as np
from pathlib import Path
import sys
from scipy.spatial import Delaunay
from typing import List, Tuple, Dict
from export_geometry import export_triangulation_data
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

class TriangulatedMask:
    """Representa uma máscara triangulada"""
    def __init__(self, mask_id: int, contour_points: np.ndarray):
        self.mask_id = mask_id
        self.contour_points = contour_points  # Array Nx2 de pontos do contorno
        self.triangles = None  # Array de triângulos (índices)
        self.shared_points = {}  # Mapeamento ponto local → global
        
class TriangulationManager:
    """Gerencia a triangulação de múltiplas máscaras"""
    def __init__(self, masks: List[np.ndarray], mask_colors: List[Tuple[int, int, int]], 
                 mask_original_points: List[List[Tuple[int, int]]]):
        self.masks = masks
        self.mask_colors = mask_colors
        self.mask_original_points = mask_original_points
        self.triangulated_masks: List[TriangulatedMask] = []
        self.global_points: List[Tuple[int, int]] = []
        self.point_merge_threshold = 5  # pixels
        
    def extract_contours(self, mask_idx: int) -> np.ndarray:
        """Extrai contorno de uma máscara usando pontos originais"""
        # Usa os pontos originais salvos (incluindo herdados)
        if mask_idx < len(self.mask_original_points):
            original_points = self.mask_original_points[mask_idx]
            if len(original_points) > 0:
                # Converte para array numpy
                points = np.array(original_points, dtype=np.int32)
                return points
        
        # Fallback: extrai do contorno da máscara (sem simplificação)
        mask = self.masks[mask_idx]
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        
        if len(contours) == 0:
            return np.array([])
        
        # Pega o maior contorno (contorno externo)
        largest_contour = max(contours, key=cv2.contourArea)
        
        # NÃO simplifica - mantém todos os pontos
        points = largest_contour.reshape(-1, 2)
        
        return points
    
    def extract_all_contours(self):
        """Extrai contornos de todas as máscaras"""
        self.triangulated_masks = []
        
        for idx, mask in enumerate(self.masks):
            contour_points = self.extract_contours(idx)
            
            if len(contour_points) >= 3:
                tri_mask = TriangulatedMask(idx, contour_points)
                self.triangulated_masks.append(tri_mask)
                print(f"  Máscara #{idx+1}: {len(contour_points)} pontos extraídos")
            else:
                print(f"  ⚠ Máscara #{idx+1}: contorno inválido, ignorada")
        
        return len(self.triangulated_masks) > 0
    
    def detect_shared_points(self):
        """Detecta pontos compartilhados entre máscaras vizinhas"""
        from scipy.spatial import cKDTree
        
        # Coleta todos os pontos de todas as máscaras
        all_points = []
        point_to_mask = []  # (mask_idx, local_point_idx)
        
        for mask_idx, tri_mask in enumerate(self.triangulated_masks):
            for point_idx, point in enumerate(tri_mask.contour_points):
                all_points.append(point)
                point_to_mask.append((mask_idx, point_idx))
        
        if len(all_points) == 0:
            return
        
        # Constrói KDTree para busca espacial eficiente
        tree = cKDTree(all_points)
        
        # Encontra grupos de pontos próximos
        # Union-Find para agrupar pontos
        parent = list(range(len(all_points)))
        
        def find(x):
            if parent[x] != x:
                parent[x] = find(parent[x])
            return parent[x]
        
        def union(x, y):
            px, py = find(x), find(y)
            if px != py:
                parent[px] = py
        
        # Para cada ponto, encontra vizinhos próximos
        for i, point in enumerate(all_points):
            # Busca pontos dentro do threshold
            indices = tree.query_ball_point(point, self.point_merge_threshold)
            
            # Une pontos próximos (mas apenas de máscaras diferentes)
            for j in indices:
                if i != j:
                    mask_i = point_to_mask[i][0]
                    mask_j = point_to_mask[j][0]
                    # Só une se forem de máscaras diferentes
                    if mask_i != mask_j:
                        union(i, j)
        
        # Agrupa pontos por componente conexa
        groups = {}
        for i in range(len(all_points)):
            root = find(i)
            if root not in groups:
                groups[root] = []
            groups[root].append(i)
        
        # Cria pool de pontos globais (usando centróide de cada grupo)
        self.global_points = []
        global_point_map = {}  # índice local → índice global
        
        for group_points in groups.values():
            # Calcula centróide do grupo
            group_coords = [all_points[i] for i in group_points]
            centroid = np.mean(group_coords, axis=0).astype(int)
            
            global_idx = len(self.global_points)
            self.global_points.append(tuple(centroid))
            
            # Mapeia todos os pontos do grupo para este ponto global
            for local_idx in group_points:
                global_point_map[local_idx] = global_idx
        
        # Atualiza mapeamento de pontos compartilhados em cada máscara
        point_counter = 0
        for mask_idx, tri_mask in enumerate(self.triangulated_masks):
            for point_idx in range(len(tri_mask.contour_points)):
                local_idx = point_counter
                global_idx = global_point_map.get(local_idx, local_idx)
                tri_mask.shared_points[point_idx] = global_idx
                point_counter += 1
        
        num_shared = sum(1 for group in groups.values() if len(group) > 1)
        print(f"  Pontos compartilhados detectados: {num_shared} grupos")
        print(f"  Total de pontos globais: {len(self.global_points)}")
    
    def triangulate_all(self):
        """Triangula todas as máscaras"""
        for tri_mask in self.triangulated_masks:
            points = tri_mask.contour_points
            
            if len(points) < 3:
                continue
            
            try:
                # Aplica triangulação Delaunay
                tri = Delaunay(points)
                
                # Filtra triângulos que estão fora da máscara
                valid_triangles = []
                mask = self.masks[tri_mask.mask_id]
                
                for simplex in tri.simplices:
                    # Calcula centróide do triângulo
                    triangle_points = points[simplex]
                    centroid = np.mean(triangle_points, axis=0).astype(int)
                    
                    # Verifica se o centróide está dentro da máscara
                    if 0 <= centroid[1] < mask.shape[0] and 0 <= centroid[0] < mask.shape[1]:
                        if mask[centroid[1], centroid[0]] > 0:
                            valid_triangles.append(simplex)
                
                tri_mask.triangles = np.array(valid_triangles)
                print(f"  Máscara #{tri_mask.mask_id+1}: {len(valid_triangles)} triângulos gerados")
                
            except Exception as e:
                print(f"  ⚠ Erro ao triangular máscara #{tri_mask.mask_id+1}: {e}")
                tri_mask.triangles = np.array([])

class ImageMaskTool:
    def __init__(self, image_path):
        self.original = cv2.imread(image_path)
        if self.original is None:
            raise ValueError(f"Não foi possível carregar a imagem: {image_path}")
        
        self.image = self.original.copy()
        self.masks = []  # Lista de máscaras
        self.mask_colors = []  # Cores para cada máscara
        self.current_points = []  # Pontos da máscara atual
        self.mouse_pos = (0, 0)  # Posição atual do mouse
        self.mode = 'view'  # 'view', 'edit', ou 'triangulation'
        self.triangulation_manager = None  # Gerenciador de triangulação
        self.show_wireframe = True  # Modo de visualização dos triângulos
        self.triangulation_opacity = 0.5  # Opacidade do overlay
        self.show_vertices = True  # Mostrar vértices dos triângulos
        self.show_all_points = False  # Mostrar todos os pontos das máscaras
        self.mask_original_points = []  # Pontos originais de cada máscara (antes da triangulação)
        self.snap_distance = 8  # Distância em pixels para "snap" em vértices existentes
        self.nearest_vertex = None  # Vértice mais próximo do cursor (para highlight)
        self.window_name = 'Image Mask Tool - Multiple Masks'
        
        # Cores predefinidas para visualização das máscaras
        self.available_colors = [
            (0, 255, 0),    # Verde
            (255, 0, 0),    # Azul
            (0, 0, 255),    # Vermelho
            (255, 255, 0),  # Ciano
            (255, 0, 255),  # Magenta
            (0, 255, 255),  # Amarelo
            (128, 255, 0),  # Verde-azulado
            (255, 128, 0),  # Azul-claro
            (128, 0, 255),  # Rosa
            (0, 128, 255),  # Laranja
        ]
        
    def find_nearest_existing_vertex(self, pos):
        """
        Encontra o vértice existente mais próximo da posição dada.
        Retorna (x, y) do vértice ou None se nenhum próximo o suficiente.
        """
        if not self.mask_original_points:
            return None
        
        min_dist = float('inf')
        nearest = None
        
        # Busca em todos os pontos de todas as máscaras
        for mask_points in self.mask_original_points:
            for point in mask_points:
                dist = np.sqrt((pos[0] - point[0])**2 + (pos[1] - point[1])**2)
                if dist < min_dist and dist <= self.snap_distance:
                    min_dist = dist
                    nearest = point
        
        return nearest
    
    def mouse_callback(self, event, x, y, flags, param):
        """Callback do mouse - atualiza posição e detecta vértices próximos"""
        if event == cv2.EVENT_MOUSEMOVE:
            self.mouse_pos = (x, y)
            
            # Atualiza vértice mais próximo se estamos em modo edição e [V] está ativo
            if self.mode == 'edit' and self.show_all_points:
                self.nearest_vertex = self.find_nearest_existing_vertex((x, y))
            else:
                self.nearest_vertex = None
    
    def calculate_boundary_intersection_points(self, new_polygon_points, existing_mask):
        """
        Calcula pontos de interseção entre o polígono novo e a borda da máscara existente.
        Retorna lista de pontos (x, y) onde as bordas se cruzam.
        """
        intersection_points = []
        
        # Extrai contorno da máscara existente
        contours, _ = cv2.findContours(existing_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not contours:
            return intersection_points
        
        # Pega o maior contorno
        existing_contour = max(contours, key=cv2.contourArea)
        existing_points = existing_contour.reshape(-1, 2)
        
        # Cria polígonos usando Shapely para cálculo preciso de interseção
        try:
            new_poly = Polygon(new_polygon_points)
            existing_poly = Polygon(existing_points)
            
            # Calcula a interseção das bordas
            if not new_poly.is_valid or not existing_poly.is_valid:
                return intersection_points
            
            # Pega a linha de interseção entre os dois polígonos
            intersection = new_poly.boundary.intersection(existing_poly.boundary)
            
            # Extrai pontos da interseção
            if intersection.is_empty:
                return intersection_points
            
            # Pode ser um ponto, multiponto, linha ou multilinha
            from shapely.geometry import Point, MultiPoint, LineString, MultiLineString
            
            if isinstance(intersection, Point):
                x, y = int(round(intersection.x)), int(round(intersection.y))
                intersection_points.append((x, y))
            elif isinstance(intersection, MultiPoint):
                for point in intersection.geoms:
                    x, y = int(round(point.x)), int(round(point.y))
                    intersection_points.append((x, y))
            elif isinstance(intersection, LineString):
                coords = list(intersection.coords)
                for coord in coords:
                    x, y = int(round(coord[0])), int(round(coord[1]))
                    intersection_points.append((x, y))
            elif isinstance(intersection, MultiLineString):
                for line in intersection.geoms:
                    coords = list(line.coords)
                    for coord in coords:
                        x, y = int(round(coord[0])), int(round(coord[1]))
                        intersection_points.append((x, y))
        except Exception as e:
            print(f"⚠ Erro ao calcular interseções: {e}")
            return intersection_points
        
        # Remove duplicatas mantendo ordem
        unique_points = []
        seen = set()
        for pt in intersection_points:
            if pt not in seen:
                seen.add(pt)
                unique_points.append(pt)
        
        return unique_points

    def extract_effective_contour_points(self, effective_mask, min_points=3):
        """
        Extrai pontos ESSENCIAIS do contorno da área efetiva.
        Usa simplificação para manter apenas vértices importantes.
        """
        # Extrai contorno da área efetiva
        contours, _ = cv2.findContours(effective_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return []
        
        # Pega o maior contorno
        main_contour = max(contours, key=cv2.contourArea)
        
        # Calcula perímetro para definir epsilon de simplificação
        perimeter = cv2.arcLength(main_contour, True)
        
        # Simplifica contorno mantendo apenas pontos essenciais
        # epsilon: quanto maior, mais simplificação (menos pontos)
        # 1% do perímetro é um bom balanço entre precisão e simplicidade
        epsilon = 0.01 * perimeter
        simplified = cv2.approxPolyDP(main_contour, epsilon, True)
        
        # Converte para lista de pontos
        contour_points = simplified.reshape(-1, 2)
        
        # Se ainda tem muito poucos pontos e precisamos de mais
        if len(contour_points) < min_points:
            # Tenta com menos simplificação
            epsilon = 0.005 * perimeter
            simplified = cv2.approxPolyDP(main_contour, epsilon, True)
            contour_points = simplified.reshape(-1, 2)
        
        return [(int(x), int(y)) for x, y in contour_points]

    def finalize_current_mask(self):
        """Finaliza a máscara atual e adiciona à lista"""
        if len(self.current_points) < 3:
            return
        
        # Cria nova máscara
        h, w = self.original.shape[:2]
        new_mask = np.zeros((h, w), dtype=np.uint8)
        points_array = np.array([self.current_points], dtype=np.int32)
        cv2.fillPoly(new_mask, points_array, 255)
        
        # Calcula a área que será efetivamente adicionada (após exclusão)
        effective_new_mask = new_mask.copy()
        for existing_mask in self.masks:
            effective_new_mask = cv2.bitwise_and(effective_new_mask, cv2.bitwise_not(existing_mask))
        
        # Filtra pontos clicados que caíram em área que será excluída
        # IMPORTANTE: Pontos reutilizados (que existem em outras máscaras) SEMPRE são mantidos
        valid_original_points = []
        for point in self.current_points:
            x, y = point
            if 0 <= y < h and 0 <= x < w:
                # Verifica se é ponto reutilizado (existe em alguma máscara)
                is_reused = False
                for mask_points in self.mask_original_points:
                    if point in mask_points or tuple(point) in mask_points:
                        is_reused = True
                        break
                
                # Mantém ponto se está na área efetiva OU se foi reutilizado
                if effective_new_mask[y, x] > 0 or is_reused:
                    valid_original_points.append(point)
        
        # ESTRATÉGIA SIMPLES:
        # 1. Usa pontos válidos clicados (incluindo reutilizados)
        # 2. Se < 3 pontos válidos, adiciona do contorno para garantir triangulação
        
        if len(valid_original_points) >= 3:
            # Suficiente - usa apenas pontos clicados
            all_points = valid_original_points
            num_contour_added = 0
        else:
            # Insuficiente - adiciona pontos do contorno simplificado
            effective_contour_points = self.extract_effective_contour_points(effective_new_mask, min_points=3)
            
            all_points = valid_original_points.copy()
            for pt in effective_contour_points:
                is_duplicate = False
                for existing_pt in all_points:
                    dist = np.sqrt((pt[0] - existing_pt[0])**2 + (pt[1] - existing_pt[1])**2)
                    if dist < 3:
                        is_duplicate = True
                        break
                if not is_duplicate:
                    all_points.append(pt)
            
            num_contour_added = len(all_points) - len(valid_original_points)
        
        # Remove áreas sobrepostas
        for existing_mask in self.masks:
            new_mask = cv2.bitwise_and(new_mask, cv2.bitwise_not(existing_mask))
        
        # Verifica se ainda há área válida
        if np.sum(new_mask) > 0:
            self.masks.append(new_mask)
            self.mask_original_points.append(all_points)
            color_idx = (len(self.masks) - 1) % len(self.available_colors)
            self.mask_colors.append(self.available_colors[color_idx])
            
            num_original = len(self.current_points)
            num_valid = len(valid_original_points)
            num_excluded = num_original - num_valid
            num_total = len(all_points)
            
            # Mensagem informativa
            if num_excluded > 0 and num_contour_added > 0:
                print(f"\n✓ Máscara #{len(self.masks)} criada: {num_valid}/{num_original} pontos ({num_excluded} excluídos) + {num_contour_added} de contorno = {num_total} total")
            elif num_excluded > 0:
                print(f"\n✓ Máscara #{len(self.masks)} criada: {num_valid}/{num_original} pontos ({num_excluded} excluídos)")
            elif num_contour_added > 0:
                print(f"\n✓ Máscara #{len(self.masks)} criada: {num_valid} pontos + {num_contour_added} de contorno = {num_total} total")
            else:
                print(f"\n✓ Máscara #{len(self.masks)} criada com {num_valid} pontos")
        else:
            print("\n⚠ Máscara vazia (área já coberta por outras máscaras)")
    
    def get_combined_mask(self):
        """Retorna máscara combinada de todas as máscaras"""
        if not self.masks:
            return np.zeros(self.original.shape[:2], dtype=np.uint8)
        
        combined = np.zeros(self.original.shape[:2], dtype=np.uint8)
        for mask in self.masks:
            combined = cv2.bitwise_or(combined, mask)
        return combined
    
    def update_display(self):
        """Atualiza a visualização com todas as máscaras"""
        self.image = self.original.copy()
        
        # Se estiver no modo triangulação, renderiza triângulos
        if self.mode == 'triangulation' and self.triangulation_manager:
            self.render_triangulation()
        else:
            # Renderiza máscaras normalmente
            overlay = self.image.copy()
            
            # Desenha cada máscara com sua cor
            for i, (mask, color) in enumerate(zip(self.masks, self.mask_colors)):
                overlay[mask > 0] = overlay[mask > 0] * 0.6 + np.array(color) * 0.4
                
                # Desenha contorno de cada máscara
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                cv2.drawContours(overlay, contours, -1, color, 2)
            
            self.image = overlay.astype(np.uint8)
            
            # Desenha todos os pontos das máscaras se habilitado
            if self.show_all_points:
                for mask_idx, points in enumerate(self.mask_original_points):
                    color = self.mask_colors[mask_idx] if mask_idx < len(self.mask_colors) else (255, 255, 255)
                    for point in points:
                        pt = tuple(map(int, point))
                        cv2.circle(self.image, pt, 4, color, -1)
                        cv2.circle(self.image, pt, 5, (255, 255, 255), 1)
            
            # Destaca vértice mais próximo quando em modo edição + [V] ativo
            if self.mode == 'edit' and self.show_all_points and self.nearest_vertex is not None:
                # Círculo amarelo pulsante ao redor do vértice próximo
                cv2.circle(self.image, tuple(self.nearest_vertex), 8, (0, 255, 255), 2)
                cv2.circle(self.image, tuple(self.nearest_vertex), 10, (0, 255, 255), 1)
            
            # Desenha os pontos e linhas da seleção atual
            if len(self.current_points) > 0:
                current_color = self.available_colors[len(self.masks) % len(self.available_colors)]
                
                # Desenha linhas conectando os pontos
                for i in range(len(self.current_points)):
                    if i > 0:
                        cv2.line(self.image, self.current_points[i-1], self.current_points[i], 
                                current_color, 2)
                
                # Linha de fechamento (pontilhada) se houver 3+ pontos
                if len(self.current_points) >= 3:
                    cv2.line(self.image, self.current_points[-1], self.current_points[0], 
                            current_color, 1, cv2.LINE_AA)
                
                # Desenha os pontos
                for point in self.current_points:
                    cv2.circle(self.image, point, 5, current_color, -1)
                    cv2.circle(self.image, point, 6, (255, 255, 255), 1)
    
    def render_triangulation(self):
        """Renderiza a triangulação das máscaras com cor média por triângulo"""
        overlay = self.original.copy()
        
        for tri_mask in self.triangulation_manager.triangulated_masks:
            if tri_mask.triangles is None or len(tri_mask.triangles) == 0:
                continue
            
            points = tri_mask.contour_points
            
            # Desenha triângulos
            for triangle in tri_mask.triangles:
                pts = points[triangle].astype(np.int32)
                
                # Calcula cor média dentro do triângulo
                # Cria máscara temporária para o triângulo
                tri_mask_img = np.zeros(self.original.shape[:2], dtype=np.uint8)
                cv2.fillPoly(tri_mask_img, [pts], 255)
                
                # Extrai pixels dentro do triângulo
                masked_pixels = cv2.bitwise_and(self.original, self.original, mask=tri_mask_img)
                
                # Calcula cor média (apenas dos pixels dentro do triângulo)
                pixels_in_triangle = masked_pixels[tri_mask_img > 0]
                if len(pixels_in_triangle) > 0:
                    avg_color = pixels_in_triangle.mean(axis=0)
                    avg_color = tuple(map(int, avg_color))
                else:
                    # Fallback: cor da máscara
                    avg_color = self.mask_colors[tri_mask.mask_id]
                
                if self.show_wireframe:
                    # Modo wireframe: triângulo com cor média + borda
                    cv2.fillPoly(overlay, [pts], avg_color)
                    cv2.polylines(overlay, [pts], True, (0, 0, 0), 1, cv2.LINE_AA)
                else:
                    # Modo filled: apenas cor média
                    cv2.fillPoly(overlay, [pts], avg_color)
            
            # Desenha vértices se habilitado
            if self.show_vertices:
                for point in points:
                    pt = tuple(point.astype(int))
                    cv2.circle(overlay, pt, 3, (255, 255, 255), -1)
                    cv2.circle(overlay, pt, 4, (0, 0, 0), 1)
        
        # Aplica overlay com transparência
        self.image = cv2.addWeighted(self.original, 1 - self.triangulation_opacity, 
                                     overlay, self.triangulation_opacity, 0)
        
        # Aplica overlay com transparência
        self.image = cv2.addWeighted(self.original, 1 - self.triangulation_opacity, 
                                     overlay, self.triangulation_opacity, 0)
    
    def draw_cursor(self, display):
        """Desenha cursor/crosshair na posição do mouse"""
        if self.mode == 'edit':
            x, y = self.mouse_pos
            current_color = self.available_colors[len(self.masks) % len(self.available_colors)]
            
            # Desenha crosshair
            size = 15
            cv2.line(display, (x - size, y), (x + size, y), current_color, 1, cv2.LINE_AA)
            cv2.line(display, (x, y - size), (x, y + size), current_color, 1, cv2.LINE_AA)
            cv2.circle(display, (x, y), 8, current_color, 1, cv2.LINE_AA)
            cv2.circle(display, (x, y), 2, current_color, -1)
    
    def run(self):
        """Executa o loop principal da aplicação"""
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(self.window_name, self.mouse_callback)
        
        print("=" * 70)
        print("FERRAMENTA DE CRIAÇÃO DE MÚLTIPLAS MÁSCARAS")
        print("=" * 70)
        print("\nModos:")
        print("  [e] - Modo EDIÇÃO (permite adicionar pontos)")
        print("  [q] - Modo VISUALIZAÇÃO (navegar pela imagem)")
        print("  [t] - Modo TRIANGULAÇÃO (visualizar triangulação das máscaras)")
        print("\nControles de Edição:")
        print("  [p] - Adicionar ponto na posição do cursor")
        print("  [z] ou [Backspace] - Remover último ponto adicionado")
        print("  [f] - Finalizar e fechar polígono (criar máscara)")
        print("  [ENTER] - Finalizar e fechar polígono (criar máscara)")
        print("\nControles Gerais:")
        print("  [u] - Desfazer (remover última máscara)")
        print("  [c] - Limpar todas as máscaras")
        print("  [r] - Resetar pontos da seleção atual")
        print("  [v] - Mostrar/ocultar todos os pontos das máscaras")
        print("  [s] - Salvar máscaras")
        print("  [ESC] - Sair")
        print("\nControles de Triangulação:")
        print("  [b] - Voltar para modo de máscaras")
        print("  [w] - Toggle wireframe/filled")
        print("  [+] - Aumentar opacidade")
        print("  [-] - Diminuir opacidade")
        print("  [h] - Mostrar/ocultar vértices")
        print("\nDica: Máscaras não se sobrepõem. Cada nova máscara")
        print("      complementa as anteriores (áreas já mascaradas são excluídas)")
        print("=" * 70)
        
        while True:
            # Adiciona informações na imagem
            display = self.image.copy()
            
            # Desenha cursor se estiver no modo edição
            self.draw_cursor(display)
            
            # Informações do status
            if self.mode == 'triangulation':
                mode_text = "TRIANGULACAO"
                info_text = f"Modo: {mode_text} | Mascaras: {len(self.masks)}"
            elif self.mode == 'edit':
                mode_text = "EDICAO"
                info_text = f"Modo: {mode_text} | Mascaras: {len(self.masks)} | Pontos: {len(self.current_points)}"
            else:
                mode_text = "VISUALIZACAO"
                info_text = f"Modo: {mode_text} | Mascaras: {len(self.masks)} | Pontos: {len(self.current_points)}"
            cv2.putText(display, info_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.7, (255, 255, 255), 2)
            cv2.putText(display, info_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                       0.7, (0, 0, 0), 1)
            
            cv2.imshow(self.window_name, display)
            key = cv2.waitKey(1) & 0xFF
            
            if key == 27:  # ESC
                break
            elif key == ord('t'):
                # Modo triangulação
                if len(self.masks) > 0:
                    self.mode = 'triangulation'
                    print(f"\n→ Modo: TRIANGULAÇÃO (processando...)")
                    self.triangulation_manager = TriangulationManager(
                        self.masks, 
                        self.mask_colors,
                        self.mask_original_points
                    )
                    
                    # Executa pipeline de triangulação
                    if self.triangulation_manager.extract_all_contours():
                        self.triangulation_manager.detect_shared_points()
                        self.triangulation_manager.triangulate_all()
                        self.update_display()
                        print(f"  ✓ Triangulação concluída! Use [b] para voltar, [w] para wireframe")
                    else:
                        print(f"  ⚠ Erro ao extrair contornos das máscaras")
                        self.mode = 'view'
                else:
                    print("\n⚠ Crie pelo menos uma máscara antes de triangular")
            elif key == ord('e'):
                # Modo edição
                if self.mode != 'triangulation':
                    self.mode = 'edit'
                    print(f"\n→ Modo: EDIÇÃO (use [p] para adicionar pontos, [q] para voltar)")
            elif key == ord('q'):
                # Modo visualização
                if self.mode != 'triangulation':
                    self.mode = 'view'
                    print(f"\n→ Modo: VISUALIZAÇÃO")
            elif key == ord('b') and self.mode == 'triangulation':
                # Voltar para modo visualização
                self.mode = 'view'
                self.update_display()
                print(f"\n→ Voltou para modo VISUALIZAÇÃO")
            elif key == ord('w') and self.mode == 'triangulation':
                # Toggle wireframe
                self.show_wireframe = not self.show_wireframe
                mode_text = "WIREFRAME" if self.show_wireframe else "FILLED"
                self.update_display()
                print(f"\n→ Visualização: {mode_text}")
            elif key == ord('+') or key == ord('='):
                if self.mode == 'triangulation':
                    self.triangulation_opacity = min(1.0, self.triangulation_opacity + 0.1)
                    self.update_display()
                    print(f"\n→ Opacidade: {self.triangulation_opacity:.1f}")
            elif key == ord('-'):
                if self.mode == 'triangulation':
                    self.triangulation_opacity = max(0.0, self.triangulation_opacity - 0.1)
                    self.update_display()
                    print(f"\n→ Opacidade: {self.triangulation_opacity:.1f}")
            elif key == ord('h') and self.mode == 'triangulation':
                # Toggle vértices
                self.show_vertices = not self.show_vertices
                status = "VISÍVEIS" if self.show_vertices else "OCULTOS"
                self.update_display()
                print(f"\n→ Vértices: {status}")
            elif key == ord('p') and self.mode == 'edit':
                # DEBUG: Adiciona ponto (reutiliza se próximo de vértice)
                if self.show_all_points and self.nearest_vertex is not None:
                    point_to_add = tuple(self.nearest_vertex)
                    self.current_points.append(point_to_add)
                    dist = np.sqrt((self.mouse_pos[0] - self.nearest_vertex[0])**2 + 
                                   (self.mouse_pos[1] - self.nearest_vertex[1])**2)
                    print(f"  ✓ #{len(self.current_points)} REUTILIZADO: {point_to_add} (dist: {dist:.1f}px)")
                else:
                    self.current_points.append(self.mouse_pos)
                    if self.show_all_points and self.mask_original_points:
                        min_d = float('inf')
                        for mp in self.mask_original_points:
                            for p in mp:
                                d = np.sqrt((self.mouse_pos[0]-p[0])**2 + (self.mouse_pos[1]-p[1])**2)
                                min_d = min(min_d, d)
                        print(f"  ✓ #{len(self.current_points)} adicionado: {self.mouse_pos} (mais próximo: {min_d:.1f}px)")
                    else:
                        print(f"  ✓ Ponto {len(self.current_points)} adicionado: {self.mouse_pos}")
                self.update_display()
            elif key == 8 or key == ord('z'):  # Backspace ou 'z'
                # Remove último ponto
                if self.current_points:
                    removed = self.current_points.pop()
                    print(f"  Último ponto removido: {removed} (restam {len(self.current_points)} pontos)")
                    self.update_display()
                else:
                    print("\n⚠ Nenhum ponto para remover")
            elif key == ord('f') or key == 13:  # 'f' ou ENTER
                # Finaliza polígono
                if len(self.current_points) >= 3:
                    self.finalize_current_mask()
                    self.current_points = []
                    self.update_display()
                else:
                    print("\n⚠ Necessário pelo menos 3 pontos para criar uma máscara")
            elif key == ord('u'):
                # Desfazer última máscara
                if self.masks:
                    self.masks.pop()
                    self.mask_colors.pop()
                    if self.mask_original_points:
                        self.mask_original_points.pop()
                    print(f"\n→ Última máscara removida. Total: {len(self.masks)}")
                    self.update_display()
                else:
                    print("\n⚠ Nenhuma máscara para remover")
            elif key == ord('c'):
                # Limpar todas as máscaras
                self.masks = []
                self.mask_colors = []
                self.mask_original_points = []
                self.current_points = []
                self.update_display()
                print("\n→ Todas as máscaras removidas")
            elif key == ord('r'):
                # Resetar pontos da seleção atual
                self.current_points = []
                self.update_display()
                print("\n→ Pontos da seleção atual resetados")
            elif key == ord('v'):
                # Toggle visualização de todos os pontos
                self.show_all_points = not self.show_all_points
                status = "VISÍVEIS" if self.show_all_points else "OCULTOS"
                total_points = sum(len(pts) for pts in self.mask_original_points)
                self.update_display()
                print(f"\n→ Pontos das máscaras: {status} ({total_points} pontos total)")
            elif key == ord('s'):
                if self.mode == 'triangulation':
                    # Exporta geometria da triangulação
                    self.export_triangulation()
                else:
                    # Salva máscaras
                    self.save_masks()
        
        cv2.destroyAllWindows()
    
    def export_triangulation(self):
        """Exporta geometria, topologia e cores da triangulação"""
        if not self.triangulation_manager:
            print("\n⚠ Nenhuma triangulação disponível")
            return
        
        print("\n" + "="*70)
        print("EXPORTAR TRIANGULAÇÃO")
        print("="*70)
        output_path = input("Digite o caminho do diretório de saída: ").strip()
        
        if not output_path:
            print("⚠ Operação cancelada")
            return
        
        try:
            export_triangulation_data(self.triangulation_manager, self.original, output_path)
        except Exception as e:
            print(f"\n❌ Erro ao exportar: {e}")
            import traceback
            traceback.print_exc()
    
    def save_masks(self):
        """Salva todas as máscaras em arquivos"""
        if not self.masks:
            print("\n⚠ Nenhuma máscara para salvar")
            return
        
        timestamp = cv2.getTickCount()
        
        # Salva cada máscara individual
        for i, mask in enumerate(self.masks):
            mask_filename = f"mask_{i+1}_{timestamp}.png"
            cv2.imwrite(mask_filename, mask)
            print(f"✓ Máscara #{i+1} salva: {mask_filename}")
        
        # Salva máscara combinada
        combined_mask = self.get_combined_mask()
        combined_filename = f"mask_combined_{timestamp}.png"
        cv2.imwrite(combined_filename, combined_mask)
        print(f"✓ Máscara combinada salva: {combined_filename}")
        
        # Salva resultado com máscara combinada aplicada
        result = cv2.bitwise_and(self.original, self.original, mask=combined_mask)
        result_filename = f"result_{timestamp}.png"
        cv2.imwrite(result_filename, result)
        print(f"✓ Resultado salvo: {result_filename}")
        
        # Salva imagem com fundo transparente (PNG com alpha)
        if self.original.shape[2] == 3:
            bgra = cv2.cvtColor(self.original, cv2.COLOR_BGR2BGRA)
            bgra[:, :, 3] = combined_mask
            alpha_filename = f"alpha_{timestamp}.png"
            cv2.imwrite(alpha_filename, bgra)
            print(f"✓ Imagem com alpha salva: {alpha_filename}")
        
        print(f"\n✓ Total: {len(self.masks)} máscaras salvas")


def main():
    if len(sys.argv) < 2:
        print("Uso: python image_mask_tool.py <caminho_da_imagem>")
        print("\nExemplo:")
        print("  python image_mask_tool.py imagem.jpg")
        sys.exit(1)
    
    image_path = sys.argv[1]
    
    if not Path(image_path).exists():
        print(f"Erro: Arquivo não encontrado: {image_path}")
        sys.exit(1)
    
    try:
        tool = ImageMaskTool(image_path)
        tool.run()
    except Exception as e:
        print(f"Erro: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
